#!/usr/bin/env python3
"""Check that an explicit Kubernetes context matches an AKS cluster with managed Istio."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


def read_json(*command):
    return json.loads(subprocess.check_output(command, text=True))


def verify(aks, kubeconfig, revision):
    if aks.get("provisioningState") != "Succeeded":
        raise ValueError("AKS provisioning is incomplete")
    mesh = aks.get("serviceMeshProfile") or {}
    if mesh.get("mode") != "Istio" or revision not in (mesh.get("istio") or {}).get("revisions", []):
        raise ValueError("requested revision is not enabled in the managed Istio add-on")
    target, = kubeconfig["clusters"]
    api = target["cluster"]
    server = urlsplit(api["server"])
    if (server.scheme != "https" or server.username or server.password
            or server.port not in (None, 443) or server.path not in ("", "/")
            or server.query or server.fragment or api.get("insecure-skip-tls-verify")
            or api.get("proxy-url") or api.get("tls-server-name")):
        raise ValueError("context must use verified HTTPS on the standard Kubernetes API endpoint")
    allowed = {host.rstrip(".").lower() for host in (aks.get("fqdn"), aks.get("privateFqdn")) if host}
    if not server.hostname or server.hostname.rstrip(".").lower() not in allowed:
        raise ValueError("Kubernetes context is not bound to the selected AKS API endpoint")


def verify_certificate_apis(discovery):
    required = {"podcertificaterequests": {"create", "get", "list", "watch"},
                "clustertrustbundles": {"create", "get", "list", "watch"}}
    if discovery.get("groupVersion") != "certificates.k8s.io/v1":
        raise ValueError("Substrate requires the stable certificates.k8s.io/v1 discovery document")
    resources = {resource["name"]: set(resource["verbs"]) for resource in discovery.get("resources", [])}
    missing = [name for name, verbs in sorted(required.items()) if not verbs <= resources.get(name, set())]
    if missing:
        raise ValueError("Substrate certificate APIs missing required operations: " + ", ".join(missing))


def verify_proxy_images(kubectl, revision, approved, probe_image):
    namespace = "uk8s-tools-k8s"
    labels = read_json(*kubectl, "get", "namespace", namespace, "-o", "json")["metadata"]["labels"]
    if labels.get("istio.io/rev") != revision or "istio-injection" in labels:
        raise ValueError("proxy provenance namespace does not select the verified Istio revision")
    configurations = read_json(*kubectl, "get", "mutatingwebhookconfigurations",
                               "-l", f"istio.io/rev={revision}", "-o", "json")
    if not any(webhook.get("clientConfig", {}).get("service", {}).get("name") == f"istiod-{revision}"
               and webhook["clientConfig"]["service"].get("namespace") == "aks-istio-system"
               for config in configurations["items"] for webhook in config.get("webhooks", [])):
        raise ValueError("no revisioned injector targets the verified managed Istio deployment")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*(?::[0-9]+)?/[a-z0-9._/-]+(?::[A-Za-z0-9._-]+)?@sha256:[a-f0-9]{64}",
                        probe_image):
        raise ValueError("proxy provenance probe requires a digest-pinned image")
    pod = {"apiVersion": "v1", "kind": "Pod",
           "metadata": {"name": "uk8s-proxy-provenance", "namespace": namespace,
                        "labels": {"sidecar.istio.io/inject": "true"}},
           "spec": {"restartPolicy": "Never", "automountServiceAccountToken": False,
                    "containers": [{"name": "probe", "image": probe_image}]}}
    response = subprocess.check_output([*kubectl, "-n", namespace, "create", "--dry-run=server", "-f", "-", "-o", "json"],
                                       input=json.dumps(pod), text=True)
    verify_injected_images(json.loads(response), revision, approved)


def verify_injected_images(pod, revision, approved):
    status = json.loads(pod["metadata"]["annotations"]["sidecar.istio.io/status"])
    if status.get("revision") != revision:
        raise ValueError("server dry run did not select the verified Istio revision")
    allowed_names = {"istio-proxy", "istio-init", "istio-validation"}
    injected = {}
    for field in ("containers", "initContainers"):
        declared = set(status.get(field) or []) & allowed_names
        actual = {item["name"]: item["image"] for item in pod["spec"].get(field, []) if item["name"] in allowed_names}
        if declared != actual.keys() or injected.keys() & actual.keys():
            raise ValueError("Istio sidecar status does not match the injected containers")
        injected.update(actual)
    refs = approved.split(",")
    exact = r"[a-z0-9][a-z0-9.-]+/[a-z0-9._/-]+(?::[A-Za-z0-9._-]+|@sha256:[a-f0-9]{64})"
    if ("istio-proxy" not in injected or len(refs) != len(set(refs)) or
            not all(re.fullmatch(exact, ref) for ref in refs) or set(refs) != set(injected.values())):
        raise ValueError("approved proxy images differ from the exact references injected by the selected revision")


def verify_fresh_catalog(kubectl, names):
    graphs = subprocess.check_output([*kubectl, "get", "crd", "resourcegraphdefinitions.kro.run",
                                      "--ignore-not-found", "-o", "name"], text=True)
    if graphs.strip():
        graph = subprocess.check_output([*kubectl, "get", "resourcegraphdefinitions.kro.run", "uk8s-secure-agent",
                                         "--ignore-not-found", "-o", "name"], text=True)
        if graph.strip():
            raise ValueError("fresh catalog replay requires the previous catalog graph to be absent")
    namespaces = read_json(*kubectl, "get", "namespaces", "-o", "json")["items"]
    existing = set()
    for namespace in namespaces:
        metadata = namespace["metadata"]
        name = metadata["name"]
        if name in names or (metadata.get("labels") or {}).get("uk8s.io/secure-agent") == "true":
            raise ValueError("fresh catalog replay requires prior agent namespaces to be absent")
        existing.add(name)
    crd = subprocess.check_output([*kubectl, "get", "crd", "secureagents.kro.run",
                                   "--ignore-not-found", "-o", "name"], text=True)
    if crd.strip() and read_json(*kubectl, "get", "secureagents.kro.run", "-o", "json")["items"]:
        raise ValueError("fresh catalog replay requires an empty SecureAgent inventory")
    if "uk8s-stack-checks" in existing:
        jobs = read_json(*kubectl, "-n", "uk8s-stack-checks", "get", "jobs", "-o", "json")["items"]
        if any(job["metadata"]["name"] in {name + "-test" for name in names} for job in jobs):
            raise ValueError("fresh catalog replay requires prior catalog self-test Jobs to be absent")


def verify_issuer(azure, kubernetes):
    if not azure or not kubernetes or azure.rstrip("/") != kubernetes.rstrip("/"):
        raise ValueError("Kubernetes token issuer does not match the issuer verified by Azure")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def issuer_discovery(issuer, open_request):
    origin = urlsplit(issuer)
    if (origin.scheme != "https" or not origin.hostname or origin.username or origin.password
            or origin.query or origin.fragment):
        raise ValueError("AKS OIDC issuer must be an HTTPS URL")
    request = Request(issuer.rstrip("/") + "/.well-known/openid-configuration")
    with open_request(request, timeout=10) as response:
        payload = response.read(65537)
    if len(payload) > 65536:
        raise ValueError("AKS OIDC discovery exceeded 64 KiB")
    discovery = json.loads(payload)
    if discovery["issuer"].rstrip("/") != issuer.rstrip("/"):
        raise ValueError("OIDC discovery issuer does not match Azure")
    jwks = urlsplit(discovery["jwks_uri"])
    if (jwks.scheme != "https" or (jwks.hostname, jwks.port) != (origin.hostname, origin.port)
            or jwks.username or jwks.password or jwks.query or jwks.fragment):
        raise ValueError("OIDC discovery returned an unexpected JWKS endpoint")
    return discovery["jwks_uri"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("subscription", "resource-group", "cluster", "context", "revision"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--print-oidc", action="store_true")
    parser.add_argument("--require-owner", action="store_true")
    parser.add_argument("--require-disposable", action="store_true")
    parser.add_argument("--require-fresh-catalog", action="store_true")
    parser.add_argument("--verify-proxy-images")
    parser.add_argument("--probe-image")
    args = parser.parse_args()
    if not re.fullmatch(r"asm-\d+-\d+", args.revision):
        parser.error("--revision must match asm-MAJOR-MINOR")
    if args.verify_proxy_images is not None and (not args.require_owner or not args.probe_image):
        parser.error("--verify-proxy-images requires --require-owner and --probe-image")
    kubectl = ["kubectl", "--context", args.context, "--request-timeout=10s"]
    try:
        aks = read_json("az", "aks", "show", "--subscription", args.subscription, "--resource-group",
                        args.resource_group, "--name", args.cluster, "--output", "json")
        kubeconfig = read_json(*kubectl, "config", "view", "--minify", "-o", "json")
        verify(aks, kubeconfig, args.revision)
        if args.require_disposable and (aks.get("tags") or {}).get("purpose") != "agent-platform-disposable-proof":
            raise ValueError("AKS target requires the exact tag purpose=agent-platform-disposable-proof")
        deployment = read_json(*kubectl, "-n", "aks-istio-system", "get", "deployment",
                               f"istiod-{args.revision}", "-o", "json")
        desired = deployment["spec"].get("replicas", 1)
        status = deployment["status"]
        if (desired < 1 or status.get("observedGeneration") != deployment["metadata"]["generation"]
                or any(status.get(key) != desired for key in ("replicas", "availableReplicas", "updatedReplicas"))):
            raise ValueError("managed Istio control plane has not completed rollout")
        verify_certificate_apis(read_json(*kubectl, "get", "--raw", "/apis/certificates.k8s.io/v1"))
        if args.require_owner:
            marker = read_json(*kubectl, "-n", "uk8s-stack-system", "get", "configmap",
                               "uk8s-stack-owner", "-o", "json")["data"]
            if marker.get("createdBy") != "scripts/stack/up.sh" or marker.get("profile") != "aks":
                raise ValueError("AKS context lacks the expected stack ownership marker")
        if args.verify_proxy_images is not None:
            verify_proxy_images(kubectl, args.revision, args.verify_proxy_images, args.probe_image)
        if args.require_fresh_catalog:
            examples = Path(__file__).resolve().parents[2] / "catalog" / "examples"
            names = {json.loads(path.read_text(encoding="utf-8"))["metadata"]["name"] for path in examples.glob("*.json")}
            if not names:
                raise ValueError("bundled catalog requests are missing")
            verify_fresh_catalog(kubectl, names)
        if args.print_oidc:
            issuer = aks["oidcIssuerProfile"]["issuerUrl"]
            kubernetes_issuer = read_json(*kubectl, "get", "--raw", "/.well-known/openid-configuration")["issuer"]
            verify_issuer(issuer, kubernetes_issuer)
            print(json.dumps({"issuer": kubernetes_issuer,
                              "jwks_url": issuer_discovery(issuer, build_opener(NoRedirect()).open)}))
            return 0
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"AKS preflight failed: {error}", file=sys.stderr)
        return 1
    print("PASS AKS target, managed Istio rollout, and Substrate certificate APIs verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
