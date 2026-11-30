# Sources and downloads

Find the original downloads, delivery inputs and source topics.<br>
For readers checking the earlier handbook provenance.

> **Historical reference.** This entry preserves the original reporting scope. Use the current site guidance and version lock for a new release. This checkout has not independently verified historical confirmations or lab claims unless current committed evidence is linked.


The current pages synthesise the selected platform work. Original documents retain their dated implementation/evidence scope. The catalog pins a Git revision and source hashes; it is deliberately not a blanket copy of local files. Public links need connectivity; the current handbook, theme and lab downloads work without this monorepo.

## Downloadable handoff assets

- [Historical work-agent prompt](downloads/WORK-AGENT-PROMPT.md.txt)
- [Release/version lock](downloads/versions.lock.json)
- Source manifest (original held back for the owner)
- Validation receipt (original held back for the owner)
- [Canary AgentTemplate and Agent](downloads/agent-canary.yaml.txt)
- [kagent render-test values](downloads/kagent-values.yaml)
- [Latest Substrate candidate render values](downloads/kagent-values-candidate.yaml)
- [1.0 ServiceNow A2A route](downloads/servicenow-a2a-route.yaml.txt)
- [A2A gRPC request](downloads/a2a-request.json)
- [Read-only explicit-context preflight](downloads/preflight.py)
- [Offline chart/schema verifier](downloads/verify_offline.py)

Copy the whole source folder for maintenance; these individual downloads are supporting files, not an automatically deployable production package.

## Stakeholder delivery sources

- [Roadmap source](downloads/roadmap.yml)
- [Published updates source](downloads/updates.yml)
- [Next-update template](downloads/update-template.yml)

## Reviewed source catalog

| Source | Handbook topic | Immutable reference |
| --- | --- | --- |
| Six-month modernisation draft | direction | Source link held back |
| Pod direction and quarterly outcomes | direction | Source link held back |
| KRO composition and extension design | architecture | Source link held back |
| Reviewed BYO onboarding patterns | architecture | Source link held back |
| Experimental four-CRD platform | knowledge | Source link held back |
| Tenant isolation entrypoint | isolation | Source link held back |
| Tenant administrative and network boundaries | isolation | Source link held back |
| Isolation regression matrix | labs | Source link held back |
| Classic phase-one evidence | evidence | Source link held back |
| Workplace runtime promotion gates | deploy | Source link held back |
| Dated AKS Agent ID test | identity | Source link held back |
| Caller-to-agent ownership request | identity | Source link held back |
| Agent-to-MCP ownership request | identity | Source link held back |
| Agent ID and app-only/OBO comparison | identity | Source link held back |
| Policy exception and fleet guardrails | isolation | Source link held back |
| Dated alpha runtime privilege inventory | isolation | Source link held back |
| Runtime blast radius | isolation | Source link held back |
| Kyverno admission and report evidence | labs | Source link held back |
| Audit-first workplace policy adaptation | labs | Source link held back |
| Runtime stakeholder brief | architecture | Source link held back |
| Runtime comparison | architecture | Source link held back |
| Independent maturity review | direction | Source link held back |
| Historical air-gap runtime assets | deploy | Source link held back |
| Bounded MCP transport and token measurement | knowledge | Source link held back |
| Logs/events triage and correlation | operations | Source link held back |
| Incident ingress options and original proof | servicenow | Source link held back |
| AKS ingress and Entra handoff | servicenow | Source link held back |
| Dated transformation proof | evidence | Source link held back |
| Existing MkDocs build conventions | handoff | Source link held back |

## Air-gap and dependency note

Mirroring an OCI image does not necessarily mirror runtime binaries, guest assets, snapshot dependencies, fonts, wheels or trusted CA material. The old runsc 0.0.9 workaround is historical. Inventory every image and runtime asset from the selected release; verify architecture, checksum, internal source and actual startup without public egress. The new chart verifier inventories rendered image references but does not prove a complete air-gap import or working runtime.
