#!/usr/bin/env python3
"""Read what already runs on a cluster, and turn it into a catalog, a health baseline and a clickable map.

    discover.py scan --context CONTEXT --out NEW_DIR     inventory.json, CATALOG.md, baseline.json, map.html
    discover.py compare BEFORE.json AFTER.json           what got worse between two baselines; exit 1 if anything did

It only lists. It never reads Secrets, pod logs, tokens or ConfigMap data, and never writes to the cluster. System prompts
go into map.html only, with anything that looks like a credential hidden; `scan --no-prompts` leaves them out. A kind it
cannot list is reported as UNKNOWN, never as empty. The output names real things, so keep it in a private
repository. Python 3.11+, standard library and kubectl. Exit 0 complete, 1 incomplete or worse, 2 usage.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
KINDS = {
    "agents": "agents.api.kagent.dev", "legacyAgents": "agents.kagent.dev", "secureAgents": "secureagents.kro.run",
    "harnesses": "harnesses.api.kagent.dev", "pools": "workerpools.ate.dev", "templates": "agenttemplates.api.kagent.dev",
    "sandboxes": "sandboxtemplates.api.kagent.dev", "models": "modelconfigs.api.kagent.dev",
    "legacyModels": "modelconfigs.kagent.dev", "servers": "remotemcpservers.api.kagent.dev",
    "legacyServers": "remotemcpservers.kagent.dev", "localServers": "mcpservers.kagent.dev",
    "routes": "httproutes.gateway.networking.k8s.io", "gateways": "gateways.gateway.networking.k8s.io",
    "policies": "agentgatewaypolicies.agentgateway.dev", "backends": "agentgatewaybackends.agentgateway.dev",
    "peerAuth": "peerauthentications.security.istio.io", "authz": "authorizationpolicies.security.istio.io",
    "network": "networkpolicies.networking.k8s.io", "graphs": "resourcegraphdefinitions.kro.run",
    "namespaces": "namespaces", "pods": "pods", "deployments": "deployments.apps", "statefulsets": "statefulsets.apps",
    "daemonsets": "daemonsets.apps", "jobs": "jobs.batch",
}


def kubectl(context, *args):
    done = subprocess.run(["kubectl", "--context", context, "--request-timeout=60s", *args], capture_output=True, text=True,
                          timeout=180)
    return done.returncode, done.stdout, done.stderr


def address(value):
    """A URL without user, password, query or fragment: those can carry a credential."""
    try:
        parts = urlsplit(str(value or ""))
        host = parts.hostname or ""
        return f"{parts.scheme}://{host}{':%d' % parts.port if parts.port else ''}{parts.path}" if host else ""
    except ValueError:
        return "(unreadable address)"


def ready(item):
    for c in item.get("status", {}).get("conditions") or []:
        if c.get("type") in ("Ready", "Accepted"):
            if c.get("status") != "True":
                return False
    return any(c.get("type") in ("Ready", "Accepted") and c.get("status") == "True"
               for c in item.get("status", {}).get("conditions") or [])


def key(item):
    meta = item["metadata"]
    return f"{meta.get('namespace', '')}/{meta['name']}"


def collect(context, run=kubectl):
    code, out, err = run(context, "api-resources", "--verbs=list", "-o", "name")
    if code:
        raise SystemExit(f"discover: cannot read the cluster: {err.strip()[:200]}")
    served, found, unknown = set(out.split()), {}, []
    for name, kind in KINDS.items():
        if kind not in served:
            found[name] = []
            continue
        code, out, err = run(context, "get", kind, "-A", "-o", "json")
        if code:
            unknown.append(f"{name}: {err.strip()[:160]}")
            found[name] = []
        else:
            found[name] = json.loads(out)["items"]
    return found, unknown


def reference(value):
    return value.get("name", "") if isinstance(value, dict) else (value or "")


def agent_tools(spec):
    """[(server, [tools] or None)] for the 1.x and the earlier shape. None means no explicit list, so every tool."""
    inline = (spec.get("template") or {}).get("inline") or {}
    declared = inline.get("tools") or (spec.get("declarative") or {}).get("tools") or []
    result, subagents = [], []
    for tool in declared:
        mcp = tool.get("mcp") or tool.get("mcpServer")
        if mcp:
            server = mcp.get("server") or mcp
            names = mcp.get("tools") or mcp.get("toolNames")
            result.append((f"{server.get('namespace') + '/' if server.get('namespace') else ''}{server.get('name', '')}",
                           sorted(map(str, names)) if names else None))
        other = tool.get("agent") or tool.get("subAgent")
        if other:
            subagents.append(reference(other))
    return result, subagents


def resolved(found):
    """Agents of both APIs. One that points at an AgentTemplate gets that template's settings, as kagent gives it."""
    templates = {key(t): t.get("spec") or {} for t in found["templates"]}
    for item in found["agents"]:
        ref = reference(((item.get("spec") or {}).get("template") or {}).get("ref"))
        body = templates.get(f"{item['metadata']['namespace']}/{ref}") if ref else None
        yield {**item, "spec": {**item["spec"], "template": {"inline": body}}} if body is not None else item
    yield from found["legacyAgents"]


def inventory(found, unknown):
    by = lambda name: {key(i): i for i in found[name]}  # noqa: E731
    models = {**by("legacyModels"), **by("models")}
    servers = {**by("localServers"), **by("legacyServers"), **by("servers")}
    harnesses, pools = by("harnesses"), by("pools")
    protected = {f"{p['metadata']['namespace']}/{t['name']}" for p in found["policies"]
                 for t in p["spec"].get("targetRefs") or [] if t.get("kind") == "HTTPRoute"
                 and ((p["spec"].get("traffic") or {}).get("jwtAuthentication") or {}).get("mode") == "Strict"}
    strict = {p["metadata"]["namespace"] for p in found["peerAuth"]
              if (p.get("spec") or {}).get("mtls", {}).get("mode") == "STRICT" and not p["spec"].get("selector")}
    denied = {p["metadata"]["namespace"] for p in found["network"]
              if not p["spec"].get("podSelector") and set(p["spec"].get("policyTypes") or []) == {"Ingress", "Egress"}
              and not p["spec"].get("ingress") and not p["spec"].get("egress")}
    managed = {i["metadata"]["name"] for i in found["secureAgents"]}
    agents = []
    old = {id(i) for i in found["legacyAgents"]}
    for item in resolved(found):
        legacy = id(item) in old
        meta, spec = item["metadata"], item.get("spec") or {}
        space, inline = meta["namespace"], (spec.get("template") or {}).get("inline") or {}
        name = reference(inline.get("modelConfig") or (spec.get("declarative") or {}).get("modelConfig") or spec.get("modelConfig"))
        tools, subagents = agent_tools(spec)
        harness = harnesses.get(f"{space}/{reference(spec.get('harnessRef'))}", {}).get("spec", {})
        pool_name = reference((harness.get("substrate") or {}).get("workerPoolRef"))
        pool = pools.get(f"{space}/{pool_name}", {}).get("spec", {})
        routes = [r for r in found["routes"] if any(
            f"/{space}/{meta['name']}" in ((m.get("path") or {}).get("value") or "") or b.get("name") in (meta["name"],)
            for rule in r["spec"].get("rules") or [] for m in (rule.get("matches") or [{}])
            for b in (rule.get("backendRefs") or [{}]))]
        findings = []
        if legacy:
            findings.append("SUB-001 pre-1.0 agent, not on Substrate")
        elif [c.get("name") for c in pool.get("sandboxClasses") or []] != ["gvisor"]:
            findings.append("SUB-001 no gVisor worker pool found for it")
        if not legacy and sorted(set(harness) & {"kagent", "codex", "claude", "byo"}) != ["kagent"]:
            findings.append("SUB-002 harness is not the kagent runtime, or was not found")
        if space not in managed:
            findings.append("SUB-002 not created by a SecureAgent")
        if any(names is None for _, names in tools):
            findings.append("SEC-002 a tool server without an explicit tool list")
        if (spec.get("template") or {}).get("ref"):
            findings.append("MAP-002 the AgentTemplate it names was not found")
        if any(f"{space}/{s}" not in servers and s not in servers for s, _ in tools):
            findings.append("MAP-002 a tool server it names does not exist")
        model = models.get(f"{space}/{name}") or models.get(name)
        if not model:
            findings.append("MAP-002 its model config was not found")
        elif model["spec"].get("apiKeySecret") or model["spec"].get("apiKeySecretRef"):
            findings.append("SEC-005 the model config uses a key Secret; check who holds the provider key")
        if not routes:
            findings.append("SEC-008 no gateway route found; find out how it is called")
        findings += [f"SEC-008 route {key(r)} has no Strict JWT policy" for r in routes if key(r) not in protected]
        if space not in strict:
            findings.append("MSH-001 no namespace-wide STRICT mutual TLS (check the mesh root too)")
        if space not in denied:
            findings.append("SEC-006 no default-deny NetworkPolicy")
        if not re.fullmatch(r"uk8s-[a-z0-9]+(-[a-z0-9]+)+", space):
            findings.append("NAM-010 namespace name")
        agents.append({"id": key(item), "api": "kagent.dev" if legacy else "api.kagent.dev", "ready": ready(item),
                       "model": f"{space}/{name}" if f"{space}/{name}" in models else name,
                       "tools": [{"server": f"{space}/{s}" if f"{space}/{s}" in servers else s, "tools": n} for s, n in tools],
                       "subagents": subagents, "skills": sorted(reference(s) for s in inline.get("skills") or []),
                       "harness": reference(spec.get("harnessRef")), "pool": pool_name, "routes": sorted(key(r) for r in routes),
                       "findings": findings})
    return {"agents": sorted(agents, key=lambda a: a["id"]),
            "models": [{"id": k, "provider": i["spec"].get("provider", ""), "model": i["spec"].get("model", ""), "ready": ready(i),
                        "url": address((i["spec"].get("openAI") or {}).get("baseUrl") or (i["spec"].get("openAI") or {}).get("baseURL")),
                        "credential": "key Secret" if i["spec"].get("apiKeySecret") or i["spec"].get("apiKeySecretRef") else
                        "actor token" if i["spec"].get("actorJwt") else "none declared"} for k, i in sorted(models.items())],
            "servers": [{"id": k, "url": address(i["spec"].get("url")), "ready": ready(i),
                         "tools": sorted(str(t.get("name", "")) for t in i.get("status", {}).get("discoveredTools") or [])}
                        for k, i in sorted(servers.items())],
            "other": {n: sorted(key(i) for i in found[n]) for n in ("secureAgents", "harnesses", "pools", "templates", "sandboxes",
                                                                    "graphs", "gateways")},
            "unused":
            {"models": sorted(k for k in models if not any(a_uses(a, "model", k) for a in agents)),
             "servers": sorted(k for k in servers if not any(a_uses(a, "tools", k) for a in agents))},
            "unknown": unknown}


HIDE = [re.compile(p, re.S) for p in (
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
    r"(?i)\b(?:bearer|basic)\s+[A-Za-z0-9+/=._~-]{12,}", r"\beyJ[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]+){1,2}",
    r"\b(?:sk-|glpat-|gh[a-z]_|github_pat_|xox[a-z]-|AKIA)[A-Za-z0-9_-]{8,}", r"(?<=://)[^/\s@]+@",
    r"""(?i)(?:api[_-]?key|token|secret|password|passwd|credential)["']?\s*[:=]\s*["']?[^\s"']{6,}""",
    r"(?<![A-Za-z0-9+/_-])(?=[A-Za-z0-9+/_-]*[0-9])(?=[A-Za-z0-9+/_-]*[A-Z])[A-Za-z0-9+/_-]{32,}={0,2}")]


def prompts(found):
    """{agent id: {text, note, hidden}} for the map only. A pattern list cannot catch every credential, so a person checks it."""
    result = {}
    for item in resolved(found):
        spec = item.get("spec") or {}
        inline, declarative = (spec.get("template") or {}).get("inline") or {}, spec.get("declarative") or {}
        text, note, hidden = inline.get("systemPrompt") or declarative.get("systemMessage"), "", 0
        if not isinstance(text, str) or not text:
            text, note = "", "Not written in the agent: it comes from a template, a ConfigMap, a Secret or its image, which this scan does not read."
        elif inline.get("promptTemplate") or declarative.get("promptTemplate"):
            note = "This is the template as written. kagent adds included ConfigMap text when it runs, which this scan does not read."
        for pattern in HIDE:
            text, n = pattern.subn("[hidden]", text)
            hidden += n
        result[key(item)] = {"text": text, "note": note, "hidden": hidden}
    return result


def skill_sources(found):
    """[[agent id, skill name, where]]. Only a path and a digest are kept: a registry or Git address can carry a credential."""
    rows = []
    for item in resolved(found):
        spec = item.get("spec") or {}
        declared = ((spec.get("template") or {}).get("inline") or {}).get("skills") or []
        if isinstance(spec.get("skills"), dict):
            declared = list(declared) + (spec["skills"].get("refs") or []) + (spec["skills"].get("gitRefs") or [])
        for s in declared:
            raw = s if isinstance(s, str) else json.dumps(s)
            digest = re.search(r"sha256:[0-9a-f]{64}", raw) or re.search(r"(?<=\"commit\": \")[0-9a-f]{40}(?=\")", raw)
            name = (s.get("name") or s.get("path") or "unnamed") if isinstance(s, dict) else s.split("@")[0].rsplit("/", 1)[-1]
            rows.append([key(item), str(name), digest.group(0) if digest else "not pinned to a digest or commit"])
    return rows


def a_uses(agent, field, name):
    return agent["model"] == name if field == "model" else any(t["server"] == name for t in agent["tools"])


def baseline(found, unknown):
    """What is healthy now, so that a change that breaks it is seen."""
    health = {}
    for name in ("agents", "legacyAgents", "secureAgents", "models", "legacyModels", "servers", "legacyServers", "routes"):
        for item in found[name]:
            good = ready(item) or any(ready({"status": p}) for p in item.get("status", {}).get("parents") or [])
            health[f"{name} {key(item)}"] = int(good)
    for name, field in (("deployments", "availableReplicas"), ("statefulsets", "readyReplicas"), ("daemonsets", "numberReady")):
        for item in found[name]:
            health[f"{name} {key(item)}"] = item.get("status", {}).get(field) or 0
    restarts = {}
    for pod in found["pods"]:
        owner = re.sub(r"(-[a-f0-9]{8,10})?-[a-z0-9]{5}$", "", pod["metadata"]["name"])
        name = f"{pod['metadata']['namespace']}/{owner}"
        restarts[name] = restarts.get(name, 0) + sum(c.get("restartCount", 0) for c in pod["status"].get("containerStatuses") or [])
    return {"health": health, "restarts": restarts, "unknown": unknown,
            "policies": sorted(f"{n} {key(i)}" for n in ("policies", "peerAuth", "authz", "network") for i in found[n])}


def worse(before, after):
    rows = [f"{k}: was {v}, now {after['health'].get(k, 'gone')}" for k, v in sorted(before["health"].items())
            if v and after["health"].get(k, 0) < v]
    rows += [f"restarts {k}: {before['restarts'].get(k, 0)} -> {v}" for k, v in sorted(after["restarts"].items())
             if k in before["restarts"] and v > before["restarts"][k]]
    rows += [f"policy gone: {p}" for p in before["policies"] if p not in after["policies"]]
    rows += [f"cannot be read now: {u}" for u in after["unknown"] if u not in before["unknown"]]
    return rows


def catalog(data, when):
    cell = lambda v: str(v).replace("|", "\\|").replace("\n", " ") or "none"  # noqa: E731
    lines = ["# Agent catalog, as running", "", f"Read from the cluster at {when} by `tools/rebuild/discover.py`. Open `map.html` to "
             "click through it. Findings are from configuration only: they say where to look.", "",
             "| Agent | Ready | Model | Tools | Calls agents | Findings |", "| --- | --- | --- | --- | --- | --- |"]
    for a in data["agents"]:
        tools = "; ".join(f"{t['server']}: {', '.join(t['tools']) if t['tools'] else '**all (no list)**'}" for t in a["tools"])
        lines.append("| " + " | ".join(cell(v) for v in (a["id"], "yes" if a["ready"] else "**no**", a["model"], tools,
                                                         ", ".join(a["subagents"]), len(a["findings"]))) + " |")
    for title, name in (("Models", "models"), ("MCP tool servers", "servers")):
        lines += ["", f"## {title}", ""]
        fields = [f for f in (data[name][0] if data[name] else {})]
        if fields:
            lines += ["| " + " | ".join(fields) + " |", "| " + " | ".join("---" for _ in fields) + " |"]
            lines += ["| " + " | ".join(cell(", ".join(i[f]) if isinstance(i[f], list) else i[f]) for f in fields) + " |" for i in data[name]]
        else:
            lines.append("None found.")
    lines += ["", "## Findings to settle", ""]
    for a in data["agents"]:
        lines += [f"- **{a['id']}**", *[f"  - {f}" for f in a["findings"] or ["none from configuration"]]]
    lines += ["", "## Not used by any agent", "", "Ask before removing anything: something else may use it.", ""]
    lines += [f"- {kind}: {name}" for kind, names in data["unused"].items() for name in names] or ["- none"]
    lines += ["", "## Unknown", "", *([f"- {u}" for u in data["unknown"]] or ["- nothing: every kind could be listed"]), ""]
    return "\n".join(lines)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent map</title><style>
*{box-sizing:border-box}body{font:15px system-ui,sans-serif;margin:0;color:#141414;background:#fff}
header{border-top:4px solid #e60000;padding:14px 20px;border-bottom:1px solid #e3e1dc}h1{font-size:20px;margin:0 0 4px}
main{display:grid;grid-template-columns:minmax(0,1fr) 430px}#map{position:relative;padding:20px}
.cols{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:56px}.col{position:relative;z-index:1}
.group{display:flex;flex-direction:column;gap:8px}h2{font-size:13px;text-transform:uppercase;color:#666462;margin:18px 0 8px}
.col>h2:first-child{margin-top:0}button.n{width:100%;text-align:left;padding:8px 11px;border:1px solid #bdb9b2;border-radius:8px;
background:#f7f4f1;font:inherit;color:inherit;cursor:pointer;overflow-wrap:anywhere}button.n small{color:#666462;display:block}
button.n.bad{border-left:5px solid #e60000}button.n.on{border-color:#1f5fa6;background:#e8f0fa}button.n.sel{outline:3px solid #1f5fa6;
background:#fff}button.n.dim{opacity:.22}button.n:focus-visible{outline:3px solid #1f5fa6}
svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}path{fill:none;stroke:#d5d1ca;stroke-width:1.2}
path.on{stroke:#1f5fa6;stroke-width:2.5}path.dim{opacity:.08}aside{border-left:1px solid #e3e1dc;padding:20px;position:sticky;top:0;
height:100vh;overflow:auto;overflow-wrap:anywhere}pre{white-space:pre-wrap;font:14px/1.5 system-ui,sans-serif;background:#f7f4f1;
border-left:4px solid #1f5fa6;padding:12px 14px;margin:0}input{font:inherit;padding:7px 10px;width:320px;max-width:60vw}
ul{margin:0;padding-left:20px}li{margin:3px 0}.warn{color:#c90000}
@media(max-width:1100px){main{grid-template-columns:1fr}aside{border:0;height:auto;position:static}.cols{gap:20px}}
</style></head><body><header><h1>Agent map</h1><div>Read from the cluster at <b>__WHEN__</b>. Click an agent to light up its model,
skills, tool servers and tools, and read its system prompt. Click it again to clear. A red edge means findings or not ready.
<span class="warn">__UNKNOWN__</span></div><p><input id="q" type="search" placeholder="Find an agent, model, skill or tool" aria-label="Find"></p></header>
<main><div id="map"><svg aria-hidden="true"></svg><div class="cols"><div class="col"><h2>Model configs</h2><div class="group" id="models"></div>
<h2>Skills</h2><div class="group" id="skills"></div></div><div class="col"><h2>Agents</h2><div class="group" id="agents"></div></div>
<div class="col"><h2>MCP tool servers</h2><div class="group" id="servers"></div></div><div class="col"><h2>Tools agents may use</h2>
<div class="group" id="tools"></div></div></div></div><aside id="side" aria-live="polite"></aside></main>
<script type="application/json" id="data">__DATA__</script><script>
const D=JSON.parse(document.getElementById('data').textContent),N=Object.create(null),P=[],$=i=>document.getElementById(i),
el=(t,x)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;return e};
function add(col,id,sub,bad,info){const k=col+':'+id;if(N[k])return k;const i=id.indexOf('/'),split=col!=='tools'&&col!=='skills'&&i>0,
b=el('button',split?id.slice(i+1):id);b.className='n'+(bad?' bad':'');b.type='button';
for(const x of[split?id.slice(0,i):'',sub])if(x)b.append(el('small',x));
b.onclick=()=>pick(k);$(col).append(b);N[k]={b,info,id,col};return k}
for(const m of D.models)add('models',m.id,m.model||m.provider,!m.ready,m);
for(const a of D.agents)add('agents',a.id,(a.ready?'ready':'NOT READY')+', '+a.findings.length+' finding(s)',!a.ready||a.findings.length,a);
for(const s of D.servers)add('servers',s.id,s.tools.length?'offers '+s.tools.length+' tool(s)':'tools not discovered',!s.ready,s);
for(const[,n]of D.skillSources)add('skills',n,'',0,{name:n});
for(const t of[...new Set(D.agents.flatMap(a=>a.tools.flatMap(t=>t.tools||[])))].sort())add('tools',t,'',0,{name:t});
for(const a of D.agents){const k='agents:'+a.id;if(N['models:'+a.model])P.push(['models:'+a.model,k]);
for(const[o,n]of D.skillSources)if(o===a.id)P.push(['skills:'+n,k]);
for(const t of a.tools){const s=N['servers:'+t.server]?['servers:'+t.server]:[];if(t.tools)for(const x of t.tools)P.push([k,...s,'tools:'+x]);
else if(s.length)P.push([k,...s])}
for(const s of a.subagents){const o='agents:'+(s.includes('/')?s:a.id.split('/')[0]+'/'+s);if(N[o])P.push([k,o])}}
for(const g of['models','skills','agents','servers','tools'])if(!$(g).childElementCount)$(g).append(el('p','none'));
const svg=document.querySelector('svg'),map=$('map');let cur=null;
function draw(){svg.replaceChildren();const o=map.getBoundingClientRect(),E=new Map();
for(const p of P)for(let i=1;i<p.length;i++){const k=p[i-1]+'\\n'+p[i];E.set(k,[p[i-1],p[i],(E.get(k)||[])[2]||p.includes(cur)])}
for(const[a,b,on]of E.values()){let p=N[a].b.getBoundingClientRect(),q=N[b].b.getBoundingClientRect();
if(!p.height||!q.height)continue;if(p.left>q.left)[p,q]=[q,p];const x1=p.right-o.left,y1=p.top+p.height/2-o.top,x2=q.left-o.left,y2=q.top+q.height/2-o.top,
e=document.createElementNS('http://www.w3.org/2000/svg','path');e.setAttribute('d',p.left===q.left?`M${x1} ${y1}C${x1+40} ${y1} ${x1+40} ${y2} ${x1} ${y2}`:
`M${x1} ${y1}C${(x1+x2)/2} ${y1} ${(x1+x2)/2} ${y2} ${x2} ${y2}`);if(cur)e.setAttribute('class',on?'on':'dim');svg.append(e)}}
const side=$('side');
function list(title,items){side.append(el('h2',title));const u=el('ul');if(!items.length)u.append(el('li','none'));for(const i of items)u.append(el('li',i));side.append(u)}
function agent(i){const p=D.prompts&&D.prompts[i.id];side.append(el('h2','System prompt'));
if(!D.prompts)side.append(el('p','Left out of this scan (--no-prompts).'));else{if(!p||p.note)side.append(el('p',p?p.note:'Not found.'));if(p&&p.text)side.append(el('pre',p.text))}
if(p&&p.hidden){const w=el('p',p.hidden+' part(s) looked like a credential and are hidden. Check the agent: a prompt must not hold one.');w.className='warn';side.append(w)}
const m=D.models.find(m=>m.id===i.model);list('Model config',m?[m.id,m.provider+' '+m.model,'credential: '+m.credential]:[(i.model||'none')+(i.model?' (not found)':'')]);
list('Skills',D.skillSources.filter(s=>s[0]===i.id).map(s=>s[1]+' ('+(s[2].startsWith('not ')?s[2]:s[2].slice(0,19)+'…')+')'));
if(!i.tools.length)list('Tools',[]);for(const t of i.tools)list('Tools from '+t.server.split('/').pop(),t.tools||['ALL (no list)']);
list('Agents it calls',i.subagents);list('Findings',i.findings);list('Runs on',[i.api,'harness: '+(i.harness||'none'),'worker pool: '+(i.pool||'none')]);list('Gateway routes',i.routes)}
function show(){side.replaceChildren();if(!cur){side.append(el('p','Choose an agent, a model, a skill, a tool server or a tool.'));return}
const n=N[cur],i=n.info,users=D.agents.filter(a=>P.some(p=>p.includes(cur)&&p.includes('agents:'+a.id))).map(a=>a.id);side.append(el('h1',n.id));
if(n.col==='agents'){side.append(el('p',(i.ready?'Ready':'Not ready')+', '+i.findings.length+' finding(s)'));agent(i);return}
if('ready'in i)side.append(el('p',i.ready?'Ready':'Not ready'));list('Used by',users);
if(n.col==='models'){list('Model',[i.provider+' '+i.model,'credential: '+i.credential]);list('Address',[i.url||'none declared'])}
if(n.col==='servers'){list('Address',[i.url||'none declared']);list('Tools it offers',i.tools.length?i.tools:['not discovered: this scan cannot say what it offers'])}
if(n.col==='skills')list('Version',[...new Set(D.skillSources.filter(s=>s[1]===i.name).map(s=>s[2]))]);
if(n.col==='tools')list('Through',D.agents.flatMap(a=>a.tools.filter(t=>(t.tools||[]).includes(i.name)).map(t=>a.id.split('/').pop()+' → '+t.server.split('/').pop())))}
function pick(k){cur=cur===k?null:k;const lit=new Set(P.filter(p=>p.includes(cur)).flat());if(cur)lit.add(cur);
const sel=cur&&N[cur],home=sel&&sel.b.closest('.col'),y=sel?sel.b.getBoundingClientRect().top:0;
for(const i in N){const b=N[i].b;b.classList.toggle('sel',i===cur);b.classList.toggle('on',lit.has(i));b.classList.toggle('dim',!!cur&&!lit.has(i));
b.style.order=sel&&b.closest('.col')!==home&&lit.has(i)?-1:0;b.setAttribute('aria-pressed',i===cur)}
for(const c of document.querySelectorAll('.col'))c.style.paddingTop='';
if(sel)scrollBy(0,sel.b.getBoundingClientRect().top-y);
if(sel&&innerWidth>1100){const top=sel.b.getBoundingClientRect().top-map.getBoundingClientRect().top-20;
for(const c of document.querySelectorAll('.col'))if(c!==home&&top>350)c.style.paddingTop=top-300+'px'}
draw();show();side.scrollTop=0;history.replaceState(null,'',cur?'#'+encodeURIComponent(cur):location.pathname+location.search)}
$('q').oninput=e=>{const q=e.target.value.toLowerCase();for(const i in N){const n=N[i],p=n.col==='agents'&&D.prompts&&D.prompts[n.id];
n.b.style.display=(JSON.stringify(n.info)+(p?p.text:'')).toLowerCase().includes(q)?'':'none'}draw()};
addEventListener('resize',draw);addEventListener('load',()=>{draw();show();let h='';try{h=decodeURIComponent(location.hash.slice(1))}catch{}if(N[h])pick(h)});
</script></body></html>
"""


def page(data, when, texts=None, sources=()):
    blob = json.dumps({**data, "prompts": texts, "skillSources": list(sources)}, sort_keys=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    unknown = f"{len(data['unknown'])} kind(s) could not be read, so this map is incomplete." if data["unknown"] else ""
    return PAGE.replace("__WHEN__", html.escape(when)).replace("__UNKNOWN__", unknown).replace("__DATA__", blob)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("scan")
    p.add_argument("--context", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--no-prompts", action="store_true", help="leave system prompts out of map.html")
    p = sub.add_parser("compare")
    p.add_argument("before")
    p.add_argument("after")
    args = parser.parse_args(argv)
    if args.command == "compare":
        rows = worse(*(json.loads(Path(f).read_text(encoding="utf-8")) for f in (args.before, args.after)))
        print("\n".join(rows) or "nothing got worse")
        return 1 if rows else 0
    out = Path(args.out)
    out.mkdir(parents=True)
    when = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    found, unknown = collect(args.context)
    data = inventory(found, unknown)
    for name, text in (("inventory.json", json.dumps(data, indent=2, sort_keys=True)), ("CATALOG.md", catalog(data, when)),
                       ("baseline.json", json.dumps(baseline(found, unknown), indent=2, sort_keys=True)),
                       ("map.html", page(data, when, None if args.no_prompts else prompts(found), skill_sources(found)))):
        (out / name).write_text(text + "\n", encoding="utf-8")
    print(f"{len(data['agents'])} agents, {len(data['models'])} models, {len(data['servers'])} tool servers, "
          f"{sum(len(a['findings']) for a in data['agents'])} findings, {len(unknown)} unreadable")
    return 1 if unknown else 0


if __name__ == "__main__":
    sys.exit(main())
