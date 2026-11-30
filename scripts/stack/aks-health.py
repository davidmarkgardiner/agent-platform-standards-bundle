#!/usr/bin/env python3
"""Check an installed stack on AKS using Kubernetes GETs and an HTTPS probe."""
import argparse
import http.client
import json
from pathlib import Path
import re
import select
import socket
import ssl
import subprocess
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[2]


def rollout_ready(resource):
    spec = resource.get("spec", {})
    status = resource.get("status", {})
    desired = spec.get("replicas", 1)
    revision = resource.get("metadata", {}).get("generation")
    if not isinstance(revision, int) or status.get("observedGeneration") != revision:
        return False
    if resource["kind"] == "DaemonSet":
        desired = status.get("desiredNumberScheduled", 0)
        return desired > 0 and status.get("numberReady") == desired and status.get("updatedNumberScheduled") == desired
    if resource["kind"] == "StatefulSet" and status.get("currentRevision") != status.get("updateRevision"):
        return False
    ready = "availableReplicas" if resource["kind"] == "Deployment" else "readyReplicas"
    return (desired > 0 and status.get("replicas") == desired
            and status.get(ready) == desired and status.get("updatedReplicas") == desired)


def conditions_ready(conditions, generation, required):
    return required <= {condition.get("type") for condition in conditions
                        if condition.get("status") == "True" and condition.get("observedGeneration") == generation}


def gateway_ready(gateway, hostname):
    listeners = gateway.get("spec", {}).get("listeners", [])
    names = {listener["name"] for listener in listeners
             if listener.get("hostname") == hostname and listener.get("protocol") == "HTTPS"}
    generation = gateway["metadata"]["generation"]
    status = gateway.get("status", {})
    return conditions_ready(status.get("conditions", []), generation, {"Programmed"}) and any(
        listener.get("name") in names and listener.get("attachedRoutes", 0) > 0
        and conditions_ready(listener.get("conditions", []), generation, {"Accepted", "Programmed", "ResolvedRefs"})
        for listener in status.get("listeners", [])
    )


def route_ready(route, hostname, path):
    generation = route["metadata"]["generation"]
    spec = route.get("spec", {})
    if hostname not in spec.get("hostnames", []):
        return False
    if not any(match.get("path", {}).get("value") == path
               for rule in spec.get("rules", []) for match in rule.get("matches", [])):
        return False
    for parent in route.get("status", {}).get("parents", []):
        ref = parent.get("parentRef", {})
        if (ref.get("name") == "uk8s-stack-app" and ref.get("namespace") == "uk8s-stack-app"
                and ref.get("sectionName") == "https"
                and conditions_ready(parent.get("conditions", []), generation, {"Accepted", "ResolvedRefs"})):
            return True
    return False


def workers_ready(pods):
    return bool(pods) and all(
        any(condition.get("type") == "Ready" and condition.get("status") == "True"
            for condition in pod.get("status", {}).get("conditions", []))
        and any(container.get("name") == "istio-proxy" and container.get("ready") is True
                for key in ("containerStatuses", "initContainerStatuses")
                for container in pod.get("status", {}).get(key, []))
        for pod in pods
    )


def readiness_job_passed(job):
    status = job.get("status", {})
    return (not status.get("active", 0)
            and any(condition.get("type") == "Complete" and condition.get("status") == "True"
                    for condition in status.get("conditions", []))
            and not any(condition.get("type") in ("Failed", "FailureTarget") and condition.get("status") == "True"
                        for condition in status.get("conditions", [])))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def gateway_status(url, ca_file):
    context = ssl.create_default_context(cafile=ca_file)
    client = build_opener(ProxyHandler({}), HTTPSHandler(context=context), NoRedirect())
    try:
        with client.open(Request(url, method="GET"), timeout=10) as response:
            return response.status
    except HTTPError as error:
        status = error.code
        error.close()
        return status


def private_gateway_status(kubectl, url, ca):
    command = [*kubectl, "-n", "uk8s-stack-app", "port-forward", "--address=127.0.0.1",
               "service/uk8s-stack-app", ":8443", "--pod-running-timeout=10s"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as forward:
        try:
            if not select.select([forward.stdout], [], [], 12)[0]:
                raise TimeoutError("timed out opening the selected Kubernetes service")
            line = forward.stdout.readline()
            port = re.fullmatch(rb"Forwarding from 127\.0\.0\.1:(\d+) -> \d+\s*", line)
            if not port:
                raise ValueError("could not forward the selected Kubernetes service")
            verified_tls = ssl.create_default_context(cadata=ca)
            with socket.create_connection(("127.0.0.1", int(port[1])), timeout=10) as raw:
                with verified_tls.wrap_socket(raw, server_hostname=url.hostname) as connection:
                    request = f"GET {url.path} HTTP/1.1\r\nHost: {url.hostname}\r\nConnection: close\r\n\r\n"
                    connection.sendall(request.encode("ascii"))
                    with http.client.HTTPResponse(connection) as response:
                        response.begin()
                        return response.status
        finally:
            if forward.poll() is None:
                forward.terminate()
                try:
                    forward.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    forward.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("--revision", required=True, help="AKS Istio revision, such as asm-1-30")
    parser.add_argument("--gateway-url", required=True, help="HTTPS URL of a protected agent route")
    parser.add_argument("--ca-file", help="CA bundle for a private gateway, if needed")
    parser.add_argument("--private-service", dest="probe_service", action="store_true",
                        help="probe the selected Kubernetes gateway service over a temporary loopback port-forward")
    parser.add_argument("--require-gitlab", action="store_true")
    args = parser.parse_args()

    url = urlsplit(args.gateway_url)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        parser.error("--gateway-url must be an HTTPS URL without credentials, query, or fragment")
    if not re.fullmatch(r"asm-\d+-\d+", args.revision):
        parser.error("--revision must match asm-MAJOR-MINOR")

    kubectl = ["kubectl", "--context", args.context, "--request-timeout=10s"]

    def get(namespace, *resource):
        command = kubectl.copy()
        if namespace:
            command += ["-n", namespace]
        output = subprocess.run(command + ["get", *resource, "-o", "json"],
                                capture_output=True, check=True, text=True)
        return json.loads(output.stdout)

    results = []

    def check(label, predicate):
        try:
            passed = bool(predicate())
        except (OSError, ValueError, KeyError, http.client.HTTPException, subprocess.SubprocessError):
            passed = False
        results.append(passed)
        print(f"{'PASS' if passed else 'FAIL'} {label}")
        return passed

    check("AKS Istio control plane rollout",
          lambda: rollout_ready(get("aks-istio-system", "deployment", f"istiod-{args.revision}")))
    expected = {json.loads(path.read_text())["metadata"]["name"] for path in (ROOT / "catalog/examples").glob("*.json")}

    agent_route = re.fullmatch(r"/agents/([^/]+)/\1-agent/", url.path)
    if not agent_route or agent_route[1] not in expected:
        parser.error("--gateway-url must use /agents/NAMESPACE/NAMESPACE-agent/ for a bundled catalog agent")

    def has_mesh_revision(namespace):
        return get(None, "namespace", namespace)["metadata"].get("labels", {}).get("istio.io/rev") == args.revision

    for namespace in ("ate-system", "kagent", "uk8s-stack-app"):
        check(f"{namespace} namespace active",
              lambda: get(None, "namespace", namespace)["status"]["phase"] == "Active")
    check("Kubernetes MCP namespace revision", lambda: has_mesh_revision("uk8s-tools-k8s"))
    for name in sorted(expected):
        check(f"{name} namespace revision and worker proxies",
              lambda: has_mesh_revision(name) and workers_ready(
                  get(name, "pods", "-l", f"ate.dev/worker-pool={name}-workers")["items"]))
    for namespace, kind, name in (
        ("ate-system", "daemonset", "atelet"),
        ("ate-system", "deployment", "ate-api-server"),
        ("ate-system", "deployment", "atenet-egress"),
        ("ate-system", "statefulset", "postgres"),
        ("kagent", "deployment", "kagent-controller"),
        ("uk8s-tools-k8s", "deployment", "uk8s-k8s-reader-mcp"),
    ):
        check(f"{namespace}/{name} rollout", lambda: rollout_ready(get(namespace, kind, name)))
    for name in ("model", "tools", "agent"):
        check(f"recorded Substrate readiness job: {name}",
              lambda: readiness_job_passed(get("kagent", "job", f"uk8s-stack-test-{name}")))
    if args.require_gitlab:
        check("GitLab MCP rollout",
              lambda: rollout_ready(get("uk8s-tools-gitlab", "deployment", "uk8s-gitlab-reader-mcp")))

    def gateway_programmed():
        gateway = get("uk8s-stack-app", "gateway.gateway.networking.k8s.io", "uk8s-stack-app")
        return gateway_ready(gateway, url.hostname)

    gateway_ok = check("application gateway programmed and configured for the probe hostname", gateway_programmed)
    def agents_ready():
        agents = get(None, "secureagents.kro.run")["items"]
        passed = {agent["metadata"]["name"] for agent in agents if agent.get("status", {}).get("selfTest") == "Passed"}
        return expected and expected <= passed

    check("all bundled catalog agent self-tests passed", agents_ready)
    namespace = agent_route[1]
    route_ok = check("selected agent route is attached and resolved",
                     lambda: route_ready(get(namespace, "httproute", f"{namespace}-agent-route"), url.hostname, url.path))
    def probe():
        if not args.probe_service:
            return gateway_status(args.gateway_url, args.ca_file)
        ca = get("uk8s-stack-checks", "configmap", "uk8s-stack-app-ca")["data"]["ca.crt"]
        return private_gateway_status(kubectl, url, ca)

    endpoint = "selected Kubernetes service" if args.probe_service else "configured HTTPS endpoint"
    check(f"{endpoint} denies unauthenticated GET",
          lambda: gateway_ok and route_ok and probe() in (401, 403))
    print(f"{sum(results)}/{len(results)} health checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
