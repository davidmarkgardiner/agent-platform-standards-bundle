#!/usr/bin/env python3
"""Guarded rebuild of the agent layer on the second engineering cluster (rules/rebuild.md).

    rebuild.py check  --contract FILE --repo DIR
    rebuild.py plan   --contract FILE --repo DIR --out PLAN.json
    rebuild.py delete --contract FILE --repo DIR --plan PLAN.json [--execute]
    rebuild.py compare RENDERED GOLDEN [--out FILE]
    rebuild.py verify --contract FILE --repo DIR --rendered FILE --out RECEIPT.json

Nothing is deleted unless: the live cluster UID is the one in the contract and is not a forbidden one; a person marked
the cluster with an unexpired ConfigMap; the repository is on the contract's own branch; every namespace is listed as
keep or delete; nothing the platform depends on is in the delete set; and a person approved the SHA-256 of this exact
plan. Deletes carry UID preconditions. Finalizers are never removed. Python 3.11+, standard library and kubectl.
Exit 0 done, 1 refused or a check failed, 2 usage.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "kro"), str(ROOT / "tools")]

MARKER = "uk8s-rebuild-target"
# Never deletable, whatever the contract says: Kubernetes, AKS, GitOps and the DICE platform layer.
PROTECTED = frozenset("""default kube-system kube-public kube-node-lease gatekeeper-system azure-arc azuredefender
    aks-command aks-istio-system aks-istio-ingress aks-istio-egress app-routing-system calico-system tigera-operator
    istio-system cert-manager external-secrets secrets-store kyverno flux-system argocd argo-cd kro kro-system kagent
    kagent-system ate-system agentgateway-system uk8s-platform-policy uk8s-stack-app uk8s-tools-k8s
    uk8s-tools-gitlab""".split())
PROTECTED_PREFIXES = ("kube-", "aks-", "azure-", "istio-", "calico-", "tigera-")
CONTRACT_KEYS = {"context", "clusterUid", "forbiddenClusterUids", "branch", "protectedBranches", "keepNamespaces",
                 "deleteNamespaces", "dataLossApproved", "sharedApprovalAcceptedBy"}
MAX_PLAN_AGE = dt.timedelta(hours=24)
NAME = re.compile(r"[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?")
UID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")


class Refused(Exception):
    pass


def need(condition, reason):
    if not condition:
        raise Refused(reason)


def now():
    return dt.datetime.now(dt.timezone.utc)


def stamp(text):
    try:
        value = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        raise Refused(f"not an ISO time: {text!r}")
    need(value.tzinfo is not None, f"time needs a zone: {text!r}")
    return value


class Cluster:
    def __init__(self, context):
        need(isinstance(context, str) and context and not context.startswith("-"), "contract: context is required")
        self.context = context

    def run(self, *args, stdin=None, ok=(0,)):
        try:
            done = subprocess.run(["kubectl", "--context", self.context, "--request-timeout=30s", *args], input=stdin,
                                  capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Refused(f"kubectl {args[0]}: {type(error).__name__}")
        if done.returncode not in ok:
            raise Refused(f"kubectl {' '.join(args[:3])} failed: {done.stderr.strip()[:300]}")
        return done

    def get(self, *args):
        return json.loads(self.run("get", *args, "-o", "json").stdout)

    def served(self):
        """Resource names as <plural>.<group> that the API server serves."""
        return set(self.run("api-resources", "--verbs=list", "-o", "name").stdout.split())

    def items(self, resource, served, *args):
        """Items of a resource; none when the API does not serve it. Any other failure refuses."""
        return self.get(resource, *args)["items"] if resource in served else []


def load_contract(path, repo):
    path = Path(path).resolve()
    for tree in (ROOT, Path(repo).resolve()):
        need(not path.is_relative_to(tree), "keep the contract outside both repositories: it names real clusters")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refused(f"contract: {error}")
    need(isinstance(data, dict) and set(data) == CONTRACT_KEYS, f"contract: keys must be exactly {sorted(CONTRACT_KEYS)}")
    for key in ("forbiddenClusterUids", "protectedBranches", "keepNamespaces", "deleteNamespaces", "dataLossApproved"):
        need(isinstance(data[key], list) and all(isinstance(item, str) for item in data[key]), f"contract: {key} is a list")
    for uid in [data["clusterUid"], *data["forbiddenClusterUids"]]:
        need(isinstance(uid, str) and UID.fullmatch(uid), "contract: a cluster UID is the UID of its kube-system namespace")
    need(data["forbiddenClusterUids"], "contract: list the UID of the first engineering cluster, and of every other cluster")
    need(data["clusterUid"] not in data["forbiddenClusterUids"], "contract: the target is a forbidden cluster")
    need(data["protectedBranches"], "contract: list the branches that must not change")
    need(isinstance(data["branch"], str) and data["branch"], "contract: branch is required")
    need(data["branch"] not in {*data["protectedBranches"], "main", "master"}, "contract: the branch is protected")
    for name in data["deleteNamespaces"]:
        need(NAME.fullmatch(name), f"contract: {name!r} is not one exact namespace name")
        need(name not in PROTECTED and not name.startswith(PROTECTED_PREFIXES), f"contract: {name} is protected")
        need(name not in data["keepNamespaces"], f"contract: {name} is both keep and delete")
    return data


def check(contract, repo):
    """Every condition that must hold before anything else. Returns (cluster, marker data)."""
    done = subprocess.run(["git", "-C", str(repo), "symbolic-ref", "--short", "HEAD"], capture_output=True, text=True)
    need(done.returncode == 0, "the repository is not on a branch")
    need(done.stdout.strip() == contract["branch"], f"the repository is not on {contract['branch']}")
    cluster = Cluster(contract["context"])
    uid = cluster.get("namespace", "kube-system")["metadata"]["uid"]
    need(uid not in contract["forbiddenClusterUids"], "STOP: this context is a forbidden cluster")
    need(uid == contract["clusterUid"], "STOP: this context is not the cluster in the contract")
    marker = cluster.get("configmap", MARKER, "-n", "kube-system").get("data") or {}
    need(marker.get("clusterUid") == uid and marker.get("purpose") == "second-engineering",
         f"kube-system/{MARKER} does not mark this cluster for the rebuild")
    need(stamp(marker.get("expires", "")) > now(), f"kube-system/{MARKER} has expired")
    writable = any(cluster.run("auth", "can-i", verb, f"configmaps/{MARKER}", "-n", "kube-system", ok=(0, 1)).stdout.strip()
                   == "yes" for verb in ("update", "patch", "delete"))
    need(not writable or contract["sharedApprovalAcceptedBy"],
         "this identity can write its own approval; use one that cannot, or have a person accept that in the contract")
    return cluster, marker


def platform_services(cluster, served):
    """Namespaces that webhooks, aggregated APIs and CRD conversion call: deleting one breaks the whole cluster."""
    found = set()
    for kind in ("validatingwebhookconfigurations.admissionregistration.k8s.io",
                 "mutatingwebhookconfigurations.admissionregistration.k8s.io"):
        for item in cluster.items(kind, served):
            found |= {hook["clientConfig"]["service"]["namespace"] for hook in item.get("webhooks", [])
                      if hook.get("clientConfig", {}).get("service")}
    for item in cluster.items("apiservices.apiregistration.k8s.io", served):
        if item["spec"].get("service"):
            found.add(item["spec"]["service"]["namespace"])
    for item in cluster.items("customresourcedefinitions.apiextensions.k8s.io", served):
        service = ((item["spec"].get("conversion") or {}).get("webhook") or {}).get("clientConfig", {}).get("service")
        if service:
            found.add(service["namespace"])
    return found


def reconcilers(cluster, served, targets):
    """GitOps objects that would put a deleted namespace back, or fight the rebuild."""
    flux = {(i["metadata"]["namespace"], i["metadata"]["name"]): i
            for i in cluster.items("kustomizations.kustomize.toolkit.fluxcd.io", served, "-A")}
    argo = cluster.items("applications.argoproj.io", served, "-A")
    problems = []
    for name, item in targets.items():
        labels = item["metadata"].get("labels") or {}
        notes = item["metadata"].get("annotations") or {}
        key = (labels.get("kustomize.toolkit.fluxcd.io/namespace"), labels.get("kustomize.toolkit.fluxcd.io/name"))
        if key[1] and not (flux.get(key) or {}).get("spec", {}).get("suspend"):
            problems.append(f"{name}: Flux Kustomization {key[0]}/{key[1]} is not suspended")
        owner = labels.get("argocd.argoproj.io/instance") or notes.get("argocd.argoproj.io/tracking-id", "").split(":")[0]
        for app in argo:
            if (app["metadata"]["name"] == owner or app["spec"].get("destination", {}).get("namespace") == name) and \
                    (app["spec"].get("syncPolicy") or {}).get("automated") is not None:  # {} means on
                problems.append(f"{name}: Argo CD Application {app['metadata']['name']} still syncs automatically")
    return problems


def platform_state(cluster, served, names):
    """UID of every kept namespace and the available replicas of its workloads, to compare after the delete."""
    state = {}
    for item in cluster.get("namespaces")["items"]:
        if item["metadata"]["name"] in names:
            state[item["metadata"]["name"]] = {"uid": item["metadata"]["uid"], "ready": {}}
    for kind, field in (("deployments.apps", "availableReplicas"), ("statefulsets.apps", "readyReplicas"),
                        ("daemonsets.apps", "numberReady")):
        for item in cluster.items(kind, served, "-A"):
            entry = state.get(item["metadata"]["namespace"])
            if entry is not None:
                entry["ready"][f"{kind}/{item['metadata']['name']}"] = item.get("status", {}).get(field) or 0
    return state


def make_plan(cluster, contract):
    served = cluster.served()
    live = {item["metadata"]["name"]: item for item in cluster.get("namespaces")["items"]}
    wanted, keep, unknown = set(contract["deleteNamespaces"]), set(), []
    for name in live:
        if name in PROTECTED or name.startswith(PROTECTED_PREFIXES) or name in contract["keepNamespaces"]:
            keep.add(name)
        elif name not in wanted:
            unknown.append(name)
    need(not unknown, "undecided namespaces, ask a person to list each as keep or delete: " + ", ".join(sorted(unknown)))
    targets = {name: live[name] for name in sorted(wanted & set(live))}
    used = sorted(set(targets) & platform_services(cluster, served))
    need(not used, "a webhook or API of the platform runs in: " + ", ".join(used))
    problems = reconcilers(cluster, served, targets)
    need(not problems, "pause GitOps first: " + "; ".join(problems))
    claims = sorted({i["metadata"]["namespace"] for i in cluster.items("persistentvolumeclaims", served, "-A")}
                    & set(targets) - set(contract["dataLossApproved"]))
    need(not claims, "stored data would be lost; a person must add to dataLossApproved: " + ", ".join(claims))
    instances = []
    for resource in ("secureagents.kro.run", "classicsecureagents.kro.run"):
        for item in cluster.items(resource, served, "-A"):
            meta = item["metadata"]
            generated = sorted(n for n, ns in live.items()
                               if (ns["metadata"].get("labels") or {}).get("kro.run/instance-name") == meta["name"])
            if meta.get("namespace") in targets or (generated and set(generated) <= set(targets)):
                instances.append({"resource": resource, "name": meta["name"], "namespace": meta.get("namespace", ""),
                                  "uid": meta["uid"]})
            else:
                need(not set(generated) & set(targets), f"{resource}/{meta['name']} owns both kept and deleted namespaces")
    return {"clusterUid": contract["clusterUid"], "branch": contract["branch"],
            "instances": sorted(instances, key=lambda i: (i["resource"], i["namespace"], i["name"])),
            "namespaces": [{"name": n, "uid": i["metadata"]["uid"]} for n, i in targets.items()],
            "keep": platform_state(cluster, served, keep)}


def digest(plan):
    body = {key: value for key, value in plan.items() if key != "created"}
    # Replica counts move by themselves, so the approval covers identities, not counts.
    body["keep"] = {name: item["uid"] for name, item in plan["keep"].items()}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def path_of(cluster, item):
    if "resource" not in item:
        return f"/api/v1/namespaces/{item['name']}"
    plural, group = item["resource"].split(".", 1)
    crd = cluster.get("customresourcedefinitions.apiextensions.k8s.io", item["resource"])
    version = next(v["name"] for v in crd["spec"]["versions"] if v["served"] and v["storage"])
    scope = f"/namespaces/{item['namespace']}" if item["namespace"] else ""
    return f"/apis/{group}/{version}{scope}/{plural}/{item['name']}"


def remove(cluster, item, wait):
    path = path_of(cluster, item)
    options = json.dumps({"apiVersion": "v1", "kind": "DeleteOptions", "preconditions": {"uid": item["uid"]},
                          "propagationPolicy": "Foreground"})
    done = cluster.run("delete", "--raw", path, "-f", "-", stdin=options, ok=(0, 1))
    if done.returncode and "NotFound" not in done.stderr and "not found" not in done.stderr:
        raise Refused(f"delete {path}: {done.stderr.strip()[:300]}")
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        probe = cluster.run("get", "--raw", path, ok=(0, 1))
        if probe.returncode:
            need("NotFound" in probe.stderr or "not found" in probe.stderr, f"cannot tell whether {path} is gone")
            return
        time.sleep(2)
    raise Refused(f"{path} is still there after {wait}s. Do not remove finalizers: report what is holding it")


def delete(cluster, marker, contract, plan, execute, wait=600):
    need(now() - stamp(plan.get("created", "")) < MAX_PLAN_AGE, "the plan is older than 24 hours; make a new one")
    fresh = make_plan(cluster, contract)
    need(digest(fresh) == digest(plan), "the cluster changed since the plan; make a new plan and have it approved")
    print(f"plan {digest(plan)}: {len(plan['instances'])} agent instance(s), {len(plan['namespaces'])} namespace(s)")
    for item in plan["instances"] + plan["namespaces"]:
        print("  delete", item.get("resource", "namespace"), item["name"])
    if not execute:
        print("dry run: nothing deleted")
        return
    need(marker.get("approvedPlan") == digest(plan) and marker.get("approvedBy"),
         f"a person must approve this plan: set approvedPlan and approvedBy in kube-system/{MARKER}")
    for item in plan["instances"] + plan["namespaces"]:
        need(cluster.get("namespace", "kube-system")["metadata"]["uid"] == contract["clusterUid"], "STOP: the cluster changed")
        remove(cluster, item, wait)
        print("deleted", item.get("resource", "namespace"), item["name"], flush=True)
    after = platform_state(cluster, cluster.served(), set(plan["keep"]))
    lost = [name for name, item in plan["keep"].items() if after.get(name, {}).get("uid") != item["uid"]]
    need(not lost, "PLATFORM DAMAGE, stop and report: " + ", ".join(lost))
    worse = [f"{name}/{w}" for name, item in fresh["keep"].items() for w, count in item["ready"].items()
             if after[name]["ready"].get(w, 0) < count]
    need(not worse, "platform workloads have fewer ready replicas, stop and report: " + ", ".join(worse))
    print(f"platform intact: {len(after)} kept namespace(s)")


# ---- compare and verify ----------------------------------------------------------------------------------------------

IGNORED_META = {"uid", "resourceVersion", "generation", "creationTimestamp", "managedFields", "ownerReferences",
                "finalizers", "selfLink", "annotations"}


def plain(value):
    if isinstance(value, dict) or hasattr(value, "items"):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def documents(path):
    from render import load_documents
    path = Path(path)
    files = sorted(p for p in path.rglob("*") if p.suffix in (".yaml", ".yml")) if path.is_dir() else [path]
    need(files, f"{path}: no YAML files")
    found = []
    for file in files:
        try:
            found += [plain(d) for d in load_documents(file) if d]
        except Exception as error:  # a file that cannot be read is never a pass
            raise Refused(f"{file}: cannot read; render Helm and Kustomize first ({error})")
    return found


# Additive policy: one more object, or one more field in one, can open what the others close.
POLICY_KINDS = {"NetworkPolicy": "networkpolicies.networking.k8s.io", "PeerAuthentication": "peerauthentications.security.istio.io",
                "AuthorizationPolicy": "authorizationpolicies.security.istio.io",
                "AgentgatewayPolicy": "agentgatewaypolicies.agentgateway.dev", "HTTPRoute": "httproutes.gateway.networking.k8s.io",
                "RoleBinding": "rolebindings.rbac.authorization.k8s.io"}
STRICT = {"NetworkPolicy", "PeerAuthentication", "AuthorizationPolicy", "AgentgatewayPolicy"}
DEFAULTS = {"protocol": "TCP"}  # filled in by the API server


def subset(want, have, where="", strict=False):
    """Paths where `have` lacks or changes something `want` sets. Lists must match exactly: an extra caller or tool counts.
    strict also reports a field that `want` does not have."""
    if isinstance(want, dict):
        if not isinstance(have, dict):
            return [where or "."]
        if where and not want and have:  # `spec: {}` means allow nothing; a document with no body at all says nothing
            return [f"{where} must be empty"]
        extra = [f"{where}.{key} is extra" for key in have if strict and key not in want and DEFAULTS.get(key) != have[key]]
        return extra + [p for key, value in want.items() for p in
                        (subset(value, have[key], f"{where}.{key}", strict) if key in have else [f"{where}.{key} missing"])]
    if isinstance(want, list):
        if not isinstance(have, list) or len(want) != len(have):
            return [f"{where} differs"]
        return [p for i, (a, b) in enumerate(zip(want, have)) for p in subset(a, b, f"{where}[{i}]", strict)]
    return [] if want == have else [f"{where} differs"]


def without_names(value, names):
    """The golden agent's own name is not a control: compare shape with each side's agent name replaced."""
    text = json.dumps(value, sort_keys=True)
    for name in sorted(names, key=len, reverse=True):
        text = text.replace(name, "AGENT")
    return json.loads(text)


def controls(docs):
    """{(kind, role): document} with the agent's name removed, so two differently named agents can be compared."""
    namespaces = [d["metadata"]["name"] for d in docs if d.get("kind") == "Namespace"]
    need(len(namespaces) == 1, f"expected one agent (one Namespace), found {len(namespaces)}")
    found = {}
    for doc in docs:
        doc = without_names(doc, namespaces)
        meta = {k: v for k, v in doc.get("metadata", {}).items() if k not in IGNORED_META}
        key = f"{doc.get('kind')}/{meta.get('name')}"
        found[key] = {**doc, "metadata": meta}
    return found


def body(doc):
    """Everything a document declares: spec, and also data, rules, roleRef, subjects and the like."""
    return {k: v for k, v in doc.items() if k not in ("apiVersion", "kind", "metadata", "status")}


def compare(rendered, golden):
    ours, reference = controls(documents(rendered)), controls(documents(golden))
    rows = []
    for key, want in reference.items():
        if key not in ours:
            rows.append({"object": key, "result": "missing", "detail": []})
            continue
        paths = subset(body(want), body(ours[key]), strict=True)
        paths += subset(want["metadata"].get("labels") or {}, ours[key]["metadata"].get("labels") or {}, "labels")
        rows.append({"object": key, "result": "differs" if paths else "matches", "detail": paths})
    rows += [{"object": key, "result": "extra", "detail": []} for key in ours if key not in reference]
    return sorted(rows, key=lambda r: (r["result"] == "matches", r["object"]))


def condition(item, *kinds):
    return any(c.get("type") in kinds and c.get("status") == "True" for c in item.get("status", {}).get("conditions", []))


def substrate(cluster, served, namespace, pods):
    """Rows showing that this namespace runs its agent on Substrate and runs nothing else (SUB-001)."""
    pool_name, harness_name = namespace + "-workers", namespace + "-harness"
    get = lambda kind: {i["metadata"]["name"]: i for i in cluster.items(kind, served, "-n", namespace)}  # noqa: E731
    agents, harnesses, pools = get("agents.api.kagent.dev"), get("harnesses.api.kagent.dev"), get("workerpools.ate.dev")
    off = [n for n, a in agents.items() if (a["spec"].get("harnessRef") or {}).get("name") != harness_name]
    yield "agents use their own Substrate harness", bool(agents) and not off, ", ".join(off) or f"{len(agents)} agent(s)"
    spec = harnesses.get(harness_name, {}).get("spec", {})
    runtime = sorted(set(spec) & {"kagent", "codex", "claude", "byo"})
    reference = ((spec.get("substrate") or {}).get("workerPoolRef") or {}).get("name")
    yield ("harness is the kagent runtime on the agent's own pool",
           set(harnesses) == {harness_name} and runtime == ["kagent"] and reference == pool_name, f"{runtime} on {reference}")
    pool = pools.get(pool_name, {}).get("spec", {})
    classes = [(c.get("name"), (c.get("configRef") or {}).get("name")) for c in pool.get("sandboxClasses") or []]
    image = pool.get("workerImage") or ""
    yield ("one gVisor worker pool, image by digest", set(pools) == {pool_name} and classes == [("gvisor", "gvisor-default")]
           and bool(re.search(r"@sha256:[a-f0-9]{64}$", image)), f"{sorted(pools)} {classes}")
    strange = [p["metadata"]["name"] for p in pods
               if (p["metadata"].get("labels") or {}).get("ate.dev/worker-pool") != pool_name
               or [c["image"] for c in p["spec"]["containers"] if c["name"] == "worker"] != [image]]
    yield "only Substrate workers run here", bool(pods) and not strange, ", ".join(strange) or f"{len(pods)} worker(s)"
    others = [f"{kind}/{name}" for kind in ("deployments.apps", "statefulsets.apps", "daemonsets.apps", "cronjobs.batch",
                                            "agenttemplates.api.kagent.dev", "sandboxtemplates.api.kagent.dev")
              for name in get(kind) if (kind, name) != ("deployments.apps", pool_name)]
    yield "no other workload, template or sandbox", not others, ", ".join(others)


def off_substrate(cluster, served, kept):
    """Agents anywhere on the cluster that the reviewed path did not make."""
    legacy = [f"{i['metadata']['namespace']}/{i['metadata']['name']}" for i in cluster.items("agents.kagent.dev", served, "-A")]
    yield "no pre-1.0 agent on the cluster", not legacy, ", ".join(legacy)
    stray = [i["metadata"] for i in cluster.items("agents.api.kagent.dev", served, "-A")
             if not i["metadata"]["namespace"].startswith("uk8s-")]
    bad = [f"{m['namespace']}/{m['name']}" for m in stray if m["namespace"] not in kept]
    known = [f"{m['namespace']}/{m['name']}" for m in stray if m["namespace"] in kept]
    yield ("no agent outside the uk8s- namespaces", not bad,
           ", ".join(bad) or ("ask the platform owner about: " + ", ".join(known) if known else ""))
    actions = {i["spec"]["policyName"]: i["spec"].get("validationActions") for i in
               cluster.items("validatingadmissionpolicybindings.admissionregistration.k8s.io", served)}
    soft = [n for n in ("uk8s-substrate-only", "uk8s-substrate-pool", "uk8s-no-legacy-agents", "uk8s-agent-pod-shape",
                        "uk8s-worker-provenance") if "Deny" not in (actions.get(n) or [])]
    yield "admission refuses anything off Substrate", not soft, "not enforcing: " + ", ".join(soft) if soft else ""


def verify(cluster, rendered, kept=()):
    """Declared against live, plus readiness and the rollout tests. Every row must pass; nothing found is not a pass."""
    served, docs, rows = cluster.served(), documents(rendered), []
    crd = {i["spec"]["names"]["kind"] + "." + i["spec"]["group"]: i["metadata"]["name"]
           for i in cluster.items("customresourcedefinitions.apiextensions.k8s.io", served)}
    namespaces = sorted({d["metadata"]["name"] for d in docs if d.get("kind") == "Namespace"})
    need(namespaces, "the rendered file has no Namespace, so there is no agent to verify")
    for doc in docs:
        group = doc["apiVersion"].rpartition("/")[0]
        kind = crd.get(f"{doc['kind']}.{group}") or (f"{doc['kind']}.{group}" if group else doc["kind"])
        meta = doc["metadata"]
        args = [kind.lower(), meta["name"]] + (["-n", meta["namespace"]] if meta.get("namespace") else [])
        done = cluster.run("get", *args, "-o", "json", ok=(0, 1))
        name = f"{doc['kind']}/{meta['name']}"
        if done.returncode:
            rows.append({"check": f"live {name}", "pass": False, "detail": done.stderr.strip()[:200]})
            continue
        live = json.loads(done.stdout)
        paths = subset(body(doc), body(live), strict=doc["kind"] in STRICT)
        paths += subset(meta.get("labels", {}), live["metadata"].get("labels") or {}, "labels")
        rows.append({"check": f"live {name}", "pass": not paths, "detail": paths})
        if doc["kind"] in ("Agent", "SecureAgent", "ModelConfig", "RemoteMCPServer", "HTTPRoute"):
            status = live.get("status", {})
            ready = condition(live, "Ready", "Accepted") or any(
                condition({"status": p}, "Accepted") for p in status.get("parents", []))
            rows.append({"check": f"ready {name}", "pass": bool(ready), "detail": ""})
    declared = {(d["kind"], d["metadata"].get("namespace"), d["metadata"]["name"]) for d in docs}
    rows += [{"check": c, "pass": bool(p), "detail": d}
             for c, p, d in off_substrate(cluster, served, PROTECTED | set(kept))]
    for namespace in namespaces:
        rows += [{"check": f"{c} ({namespace})", "pass": bool(p), "detail": d} for c, p, d in
                 substrate(cluster, served, namespace, cluster.get("pods", "-n", namespace)["items"])]
        for kind, resource in POLICY_KINDS.items():
            extra = sorted(i["metadata"]["name"] for i in cluster.items(resource, served, "-n", namespace)
                           if (kind, namespace, i["metadata"]["name"]) not in declared)
            rows.append({"check": f"no undeclared {kind} in {namespace}", "pass": not extra, "detail": ", ".join(extra)})
        pods = cluster.get("pods", "-n", namespace)["items"]
        running = [p for p in pods if p["status"].get("phase") == "Running"]
        sound = [p for p in running if condition(p, "Ready")]
        restarts = sum(c.get("restartCount", 0) for p in running for c in p["status"].get("containerStatuses", []))
        rows.append({"check": f"pods {namespace}", "pass": bool(sound) and len(sound) == len(running),
                     "detail": f"{len(sound)}/{len(running)} ready, {restarts} restart(s)"})
        jobs = [j for j in cluster.get("jobs.batch", "-n", namespace)["items"]
                if (j["metadata"].get("labels") or {}).get("uk8s.io/rollout-test")]
        jobs += [j for j in cluster.items("jobs.batch", served, "-A", "-l", f"uk8s.io/rollout-test-agent={namespace}")
                 if j["metadata"]["namespace"] != namespace]
        roles = {(j["metadata"].get("labels") or {}).get("uk8s.io/rollout-test") for j in jobs if condition(j, "Complete")
                 and now() - stamp(j["status"].get("completionTime", "")) < dt.timedelta(hours=1)}
        failed = [j["metadata"]["name"] for j in jobs if condition(j, "Failed")]
        rows.append({"check": f"rollout tests {namespace}", "pass": {"allowed", "stranger"} <= roles and not failed,
                     "detail": f"complete in the last hour: {sorted(r for r in roles if r)}; failed: {failed}"})
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "plan", "delete", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--contract", required=True)
        p.add_argument("--repo", required=True)
        if name in ("plan", "verify"):
            p.add_argument("--out", required=True)
        if name == "delete":
            p.add_argument("--plan", required=True)
            p.add_argument("--execute", action="store_true")
        if name == "verify":
            p.add_argument("--rendered", required=True)
    p = sub.add_parser("compare")
    p.add_argument("rendered")
    p.add_argument("golden")
    p.add_argument("--out")
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            rows = compare(args.rendered, args.golden)
            for row in rows:
                print(f"{row['result']:8} {row['object']}" + (": " + "; ".join(row["detail"]) if row["detail"] else ""))
            if args.out:
                Path(args.out).write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
            return 0 if all(r["result"] == "matches" for r in rows) else 1
        contract = load_contract(args.contract, args.repo)
        cluster, marker = check(contract, args.repo)
        if args.command == "check":
            print("OK: the approved second engineering cluster and branch")
        elif args.command == "plan":
            plan = {**make_plan(cluster, contract), "created": now().isoformat()}
            with open(args.out, "x", encoding="utf-8") as out:
                json.dump(plan, out, indent=2)
            print(f"plan {digest(plan)}\nkeep:   {', '.join(sorted(plan['keep']))}\n"
                  f"delete: {', '.join(i['name'] for i in plan['namespaces']) or 'nothing'}\n"
                  f"A person reviews it, then sets approvedPlan and approvedBy in kube-system/{MARKER}.")
        elif args.command == "delete":
            plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
            delete(cluster, marker, contract, plan, args.execute)
        else:
            rows = verify(cluster, args.rendered, contract["keepNamespaces"])
            commit = subprocess.run(["git", "-C", args.repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            dirty = bool(subprocess.run(["git", "-C", args.repo, "status", "--porcelain"], capture_output=True, text=True).stdout)
            rows.append({"check": "repository has no uncommitted changes", "pass": not dirty, "detail": ""})
            passed = all(r["pass"] for r in rows)
            with open(args.out, "x", encoding="utf-8") as out:
                json.dump({"verdict": "PASS" if passed else "FAIL", "commit": commit, "branch": contract["branch"],
                           "time": now().isoformat(), "checks": rows}, out, indent=2)
            for row in rows:
                print("PASS" if row["pass"] else "FAIL", row["check"], row["detail"] or "")
            return 0 if passed else 1
    except Refused as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"REFUSED: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
