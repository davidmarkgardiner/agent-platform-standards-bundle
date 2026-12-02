# Specialist agent cards

These five proposed specialists can take a request on their own or contribute evidence to another agent's investigation. The cards describe the intended access and skills. Verify the owner, data scope, and exact tool names on V2 before granting access.

| Agent | Job | MCP access proposed for the first rollout |
| --- | --- | --- |
| [Scout](#scout) | Inspect Kubernetes workloads and cluster state | Kubernetes read-only |
| [Accord](#accord) | Assess OC6 controls and policy evidence | Governed compliance data read-only |
| [Sift](#sift) | Triage image vulnerabilities and CVEs | Image scan findings read-only |
| [Dispatch](#dispatch) | Triage ServiceNow incidents and queue items | ServiceNow and Kubernetes read-only |
| [Pulse](#pulse) | Investigate metrics across approved clusters | Grafana read-only |

## Scout

![Scout examines a cluster of miniature servers with binoculars.](images/crew/scout.png)

**Kubernetes investigator** · Proposed agent name `uk8s-scout-cluster-agent`

| | |
| --- | --- |
| Question it answers | What is running, what changed, and what do workload status, events and logs tell us? |
| MCP tools | Kubernetes read-only reference grants `k8s_get_resources`, `k8s_describe_resource`, `k8s_get_events` and `k8s_get_pod_logs`. Scope each call to the requested cluster and approved namespaces. |
| Skill | Adapt the existing **Cluster health triage** skill for standalone investigations and cross-cluster comparisons. |
| Handoffs | Send an image digest to Sift for CVE correlation, or a workload and time window to Pulse for metrics. Return resource references and evidence to Dispatch or Sentinel. |
| First proof | Explain a known failing workload on V2 and cite its deployment status, relevant event and log excerpt. |

[Cluster health triage](https://github.com/davidmarkgardiner/agent-platform-standards-bundle/blob/main/examples/gitops/skills/uk8s-cluster-health-triage/SKILL.md) · [Kubernetes MCP reference](https://github.com/davidmarkgardiner/agent-platform-standards-bundle/blob/main/docs/REAL-TOOLS.md)

## Accord

![Accord compares a checklist with neatly stacked policy folders.](images/crew/accord.png)

**OC6 compliance analyst** · Proposed agent name `uk8s-accord-compliance-agent`

| | |
| --- | --- |
| Question it answers | Which OC6 controls are unmet, and where is the evidence missing or stale? |
| MCP tools | Approved governed-data MCP with scoped reads for OC6 control definitions, evidence, and recorded exceptions. Exact tool names and datasets are open. |
| Skill | Draft **OC6 evidence review**. Map findings to control IDs and distinguish a confirmed violation, missing evidence, and an approved exception. |
| Handoffs | Ask Scout for a workload fact or Sift for an image finding when a control needs corroboration. Return control IDs, evidence dates and finding status. |
| First proof | Evaluate a known control with a recorded result and a second control with incomplete evidence. Cite the source for both. |

[Governed data workflow](handbook/workflow-decks/governed-data.html)

## Sift

![Sift scans a sealed container cube for warning indicators.](images/crew/sift.png)

**Image vulnerability analyst** · Proposed agent name `uk8s-sift-vulnerability-agent`

| | |
| --- | --- |
| Question it answers | Which CVEs affect this exact image digest, and which findings need triage first? |
| MCP tools | Approved scanner or registry findings MCP. Read scan results by digest, affected packages, severity, fix availability and scan timestamps. Exact tool names and backend are open. |
| Skill | Draft **Image vulnerability triage**. Match by digest, cite scan age, and report package, CVE and fixed version when available. |
| Handoffs | Accept a deployed digest from Scout or an incident image from Dispatch. Supply evidence to Accord for a control or Dispatch for incident triage. |
| First proof | Read a known scan by digest and correlate a finding with the corresponding deployed image. |

## Dispatch

![Dispatch sorts incident tickets at a service desk.](images/crew/dispatch.png)

**ServiceNow incident triage** · Proposed agent name `uk8s-dispatch-incident-agent`

| | |
| --- | --- |
| Question it answers | Which incidents need attention, what evidence do we have, and what should the responder do next? |
| MCP tools | ServiceNow queue and incident reads for an approved assignment group. Exact tool names are open. Kubernetes read-only reference grants `k8s_get_resources` and `k8s_get_events` provide workload context. |
| Skill | Adapt **Support ticket triage** for ServiceNow. Summarize impact, draft work notes and propose routing or escalation for a responder. |
| Handoffs | Ask Scout for deeper cluster evidence, Pulse for a metrics timeline or Sift for image findings. Send the combined incident summary back to the responder. |
| First proof | Read a test incident, correlate it with a known Kubernetes event, and return a draft update for review. Validate any future incident write grant separately against its permitted fields and approvals. |

[Support ticket triage](https://github.com/davidmarkgardiner/agent-platform-standards-bundle/blob/main/examples/gitops/skills/uk8s-support-ticket-triage/SKILL.md) · [ServiceNow workflow](handbook/workflow-decks/servicenow-intake.html)

## Pulse

![Pulse studies time-series graphs on several dashboard screens.](images/crew/pulse.png)

**Grafana observability investigator** · Proposed agent name `uk8s-pulse-observability-agent`

| | |
| --- | --- |
| Question it answers | When did the symptom begin, what changed, and which approved clusters or services show it? |
| MCP tools | Grafana reference tools `list_datasources`, `search_dashboards`, `get_dashboard_summary`, `get_dashboard_panel_queries`, `query_prometheus` and `generate_deeplink`. Restrict access to approved data sources and cluster labels. |
| Skill | Adapt **Grafana incident evidence pack** from the reference workflow. Record the datasource, query, time range and dashboard link for each observation. |
| Handoffs | Ask Scout to check a workload or rollout implicated by metrics. Send a reproducible timeline to Dispatch or Sentinel. |
| First proof | Reproduce a known metric spike on an approved cluster and link the query and time window. |

[Grafana investigation workflow and tool bindings](handbook/workflow-decks/grafana-investigation.html)

## How they connect

A caller can start with any card. Each agent uses its own identity and tool grants through Agent Gateway. In a chain, pass the smallest evidence request the next agent needs, such as an incident reference, cluster and namespace, control ID, image digest, or time window. Return evidence to the initiating agent. Review caller-to-agent access for each handoff.

```mermaid
flowchart LR
    U[Approved caller] --> D[Dispatch]
    D --> S[Scout]
    D --> P[Pulse]
    S --> V[Sift]
    C[Accord] --> S
    C --> V
    S --> K[Kubernetes MCP via Agent Gateway]
    D --> K
    D -. image finding .-> V
    D --> N[ServiceNow MCP via Agent Gateway]
    P --> G[Grafana MCP via Agent Gateway]
    V --> I[Scan findings MCP via Agent Gateway]
    C --> O[OC6 data MCP via Agent Gateway]
```

For example, Dispatch reads an incident, Scout returns the affected workload and image digest, Pulse returns the metrics timeline, and Sift adds confirmed CVE findings when relevant. Dispatch brings the evidence together for the incident owner. The arrows show evidence requests and planned MCP access. Each grant still requires approval.

## Next rollout goal

Use [milestone 3 of the V2 rollout](https://github.com/davidmarkgardiner/agent-platform-standards-bundle/blob/main/docs/V2-WORK-AGENT-MILESTONES.md#3-deploy-and-verify-the-remaining-agents-one-at-a-time) to deploy these agents one at a time after the Sentinel pilot passes. Reconcile each card with the V2 tool inventory and use the approved skills, callers and named grants. Verify one standalone task per agent, then prove the Dispatch → Scout and Pulse incident chain with one trace and the evidence it returned.

Artwork generated in Higgsfield using the existing Sentinel illustration as the style reference.
