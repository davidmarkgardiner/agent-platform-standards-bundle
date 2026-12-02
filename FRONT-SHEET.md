# Agent Platform Standards

Use this folder as the golden standard for comparing a work branch's declared kagent, Agent Substrate and Istio configuration. Record the target branch and exact commit alongside the bundle revision when you report gaps.

| Read in order | What it gives you |
| --- | --- |
| [V2 work-agent goals](docs/V2-WORK-AGENT-MILESTONES.md) | **Copy this one sheet into the work agent.** Prove Hello and both MCP backends on V2 first, then roll out Sentinel, Assay and Lookout and assess V1 |
| [Specialist agent cards](docs-site/specialist-agent-cards.md) | Follow-on goal after the current V2 rollout is verified. Five agents, proposed tool grants, skills and handoffs |
| [START-HERE.md](START-HERE.md) | Operating limits, approval points and detailed prompts for each stage |
| [V1 hardening worksheet](docs/V1-HARDENING-WORKSHEET.md) | Copy-ready work-agent prompt to inventory V1, verify a candidate on V2, and propose targeted hardening |
| [Start here](WORK-AGENT-PROMPT.md#start-here-the-live-v2-cluster) and the [align skill](skills/align-v2-cluster/SKILL.md) | The task: discover the live V2 cluster, publish its map, and bring it up to the standard in place |
| [Desired state](DESIRED-STATE.md) | What done means for the new build, with the evidence for each line |
| [V2 checklist](WORK-CHECKLIST.md) | What to tick off, with evidence: see, compare, branch, build, roll out, match the docs, then V1 |
| [From the lab to work](LAB-TO-WORK.md) | What must match the lab, and what the AKS Istio add-on and GitOps change |
| [How it should look](examples/golden/REFERENCE.md) | Building, authentication and encryption: YAML, wrong ways, checks and expected results |
| [Golden YAML](examples/golden/README.md) | Exactly what a secure, encrypted agent looks like |
| [Human prerequisites](HUMAN-PREREQUISITES.md) | Facts and evidence owners supply privately |
| [AGENTS.md](AGENTS.md) and [BUNDLE.md](BUNDLE.md) | Bundle instructions and where to find each standard |
| [Rule index](rules/README.md) | Standards, reviewers and evidence labels |
| [kagent 0.9 profile](profiles/kagent-0.9/README.md) | Applicability for the first work comparison |
| [Production readiness](skills/production-readiness/SKILL.md) and [work-agent prompt](WORK-AGENT-PROMPT.md) | The comparison, gap report and handoff |

## Check the bundle offline

From this folder, run `./verify-bundle.sh` with Bash, Python 3.11 or newer, and local Git. It checks the file inventory and SHA-256 hashes, scans the shipped text, runs the bundle checker and exercises the offline readiness and bundle tests. No credentials or cluster access are needed.

## V1 repository comparison

For the V2 rollout, start with the [work-agent goals](docs/V2-WORK-AGENT-MILESTONES.md) and compare V1 after V2 is accepted. For the V1 repository comparison, confirm its actual kagent pin and record the deployed GitOps path, branch and commit. Follow the work-agent prompt to compare and scan that subtree offline. Keep the report in a private directory outside the target. Record gaps by rule and severity with evidence, an owner and the next check. Mark missing facts as unknown and report them alongside the gap closure plan.

**Lab-proven** applies to the specific lab receipt and versions linked by the rule. **Upstream-recommended** cites guidance for the named component and version. **Work-unverified** stays in effect until there is attributable evidence from the work environment. The local [lab evidence](evidence/) and [version pins](versions.lock.json) establish what can be compared.

## Open lab gaps

- The platform gateway reaches the kagent controller over HTTP, and the agentgateway controller fetches JWKS over HTTP. The Substrate model route also has a plaintext hop. [Transport gaps](docs/PRODUCTION-READINESS.md)
- The lab kagent fence closed the tested F1/F2 paths. F3 still has six controller-bypass cells through Substrate egress. [Connectivity evidence](evidence/connectivity-matrix.md)
- Native agent MCP calls failed before gateway authorization. Actor JWT allow and deny remain unverified. [Native tool gap](docs/PRODUCTION-READINESS.md)

## Lab rebuild

On a separately authorized disposable lab host, prepare the [cluster prerequisites](docs/CLUSTER.md#prerequisites) and run `cluster/rebuild.sh` to build the pinned kind lab. See the [run record](docs/CLUSTER.md#run-record) for the evidence available for the full rebuild.

The offline checks and work comparison leave the work cluster untouched. Work clusters are changed only by the [align skill](skills/align-v2-cluster/SKILL.md), on the approved V2 cluster, within the [RBD rules](rules/rebuild.md). Keep every other cluster command in this folder confined to the separately authorized lab.
