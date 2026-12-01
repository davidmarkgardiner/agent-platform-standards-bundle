# Work-agent prompt for V1 hardening with V2 proof

Read `START-HERE.md` in the standards bundle and follow “Do not disrupt what is there.”
Use the bundle's `WORK-CHECKLIST.md` and its STOP points. Start with the read-only
assessment below. Carry the candidate through review, V2 deployment and testing as
the existing approvals arrive. The final deliverable is an evidence-backed proposal
for the V1 owner.

Keep the original checkout and V1 branch untouched. Work in your own clone.
Use repository evidence for V1 and read-only access for V2. Work cluster changes
go through the owner-approved GitOps process. Obtain approval before pushing the
candidate, changing existing files, or running a test that invokes a live agent.

## 1. Establish the two workplace baselines

- Record the supplied standards commit, the original V1 branch and commit, and the
  V2 GitOps source branch, path and deployed commit. Record the receiving checkout's
  branch, commit and status. Use the V1 repository and any owner-supplied deployment
  receipts for V1. Record whether those receipts establish what is deployed today.
- Confirm the V2 context and its `kube-system` UID with the platform owner. Take
  the read-only V2 baseline and compare it with the supplied reference using
  bundle's `LAB-TO-WORK.md`. Keep the reference, workplace V2 observations
  and V1 repository declarations individually attributable.
- Reconcile the estimate of six agents and six MCP servers. Count unique agents,
  unique MCP backends and agent-to-MCP grants separately. Identify shared backends,
  unused definitions and unresolved references. List differences between rendered
  intent and the available deployment evidence.

Use one row per agent-to-MCP grant, with additional rows for agents with no grant
or with an unresolved grant. Include an agent's model and skill bindings even
when it has no MCP.

| Agent and owner | Caller, identity and audience | MCP route, backend and named tools | ModelConfig, model route and identity | Skill source, version or digest | V1 source and revision | V2 observation and reference | Finding |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `<AGENT_AND_OWNER>` | `<CALLER_CONTRACT>` | `<GRANT_OR_NONE>` | `<MODEL_CONTRACT>` | `<SKILL_ARTIFACT>` | `<PATH_AND_SHA>` | `<RECEIPT_AND_REFERENCE>` | `<STATUS>` |

## 2. Review each component and policy

Use the golden reference at `examples/golden/REFERENCE.md`, the applicable
profile under `profiles/`, and `naming/CONVENTION.md` in the bundle.
Record API versions and supported fields before proposing replacements.

| Review | What to trace and compare |
| --- | --- |
| Agentgateway | Listener TLS, route attachments and backend resolution. Trace approved callers to each agent and each agent identity to its MCP routes. Check issuer, audience and subject, route and operation allowlists, backend permissions, and whether direct MCP access is blocked by enforced network and mesh policy. |
| kagent and runtime | Controller and agent versions, A2A authentication, ServiceAccounts and runtime identity, ModelConfig and provider credentials by reference, RemoteMCPServer mappings, skill source and pin, runtime egress, and self-tests. Follow every model, tool and skill reference to its owner. A skill's instructions do not grant an operation. |
| KRO | Installed KRO and CRD versions, ResourceGraphDefinitions, SecureAgent inputs, catalog grants, generated children, admission and readiness. Identify which controls the graph generates, which the shared stack supplies, and which fields or APIs V1 can use today. |
| Transport and network | Walk caller → ingress → gateway → controller or agent, agent → gateway → MCP → backend, and agent → model gateway → provider. Include skills delivery, runtime callbacks, DNS, identity and telemetry where present. Record TLS termination, peer validation, plaintext rejection and runtime evidence for each applicable hop. Account for mesh membership, default deny and exact permitted identities. Check that only approved traffic can reach MCPs through agentgateway, with named exceptions for required platform dependencies. |
| Naming | Compare namespace, agent, service account, routes, policies, models, skills and labels with the convention. Record dependent callers and routes for any proposed rename. Preserve live names until an owner approves a compatibility and migration plan. |

Write one row per agent, shared component or policy finding. Include the rule,
V1 and V2 evidence, impact, smallest compatible V1 change, owner, prerequisites,
test and rollback. Classify it as matched, gap, stronger control, approved
exception or unknown. Prioritise unintended access, then plaintext exposure,
then compatibility and naming. Identify changes that depend on a V2-only API or
platform upgrade and defer them from the V1 hardening proposal.

## 3. Prepare the candidate and prove it on V2

1. Preserve the original V1 branch as the comparison baseline. In your own clone,
   prepare one new candidate branch from the exact deployed V2 source revision,
   following checklist sections 3 and 4. Record the baseline and candidate refs
   and SHAs, and verify that CI and GitOps do not deploy directly from the
   candidate. Use the receiving repository's actual renderer and schema versions.
   Check the existing tests on the baseline, then render, validate and review
   the candidate. Bring existing-file changes to their owners with the exact diff.
2. Use the approved V2 GitOps path for one reviewed change at a time. The owner
   merges it and GitOps deploys it. Check the V2 UID and reconciled commit before
   collecting proof. If the deployed commit differs from the candidate SHA,
   confirm the rendered change is the reviewed candidate and record both SHAs.
   Capture before and after baselines and run the same existing
   and rollout tests. Follow the checklist through V2 documentation and owner
   acceptance. Stop at its gates. If a baseline regresses, bring the rollback
   diff to its owner and record recovery evidence.
3. With approved test identities and scope, check that an allowed caller can
   complete the expected agent task, including its approved MCP operation, model
   invocation and skill load. Use existing approved checks or owner-run tests
   for missing token, refused caller or audience, ungranted operation, direct MCP access and
   plaintext on a protected hop. Match each refusal to its allowed control and
   collect runtime transport evidence for the same paths. Record what could not
   be exercised. A passing render or configured `STRICT` policy supports a
   configuration claim. A V2 runtime claim requires a receipt from V2.

## 4. Hand off the branches and Markdown

Compare the pinned original V1 branch with the tested candidate. For example, use
`git diff --name-status "$V1_SHA" "$CANDIDATE_SHA"` and
`git diff --name-status "$V2_BASE_SHA" "$CANDIDATE_SHA"`. Use the second comparison
to distinguish the hardening changes from pre-existing V1/V2 differences.
Once the V2 owner accepts the proof, map each proposed V1 change to a V2 receipt
and explain how it fits V1's installed APIs, callers and deployment contract.
Track any still-unverified V1 behaviour and the acceptance tests V1 would need
after a separately approved rollout.

Deliver the two branch refs and their exact SHAs, the diff links if available,
and these Markdown files in the agreed location:

- `BASELINE.md` records the counts, contract worksheet, versioned sources and owners.
- `V2-VERIFICATION.md` records the candidate diff, reconciled revision, V2 receipts,
  checks passed, failed or unverified, and any rollback outcome.
- `V1-HARDENING-PLAN.md` records each proposed diff or path, what it improves, its
  V2 receipt, V1 compatibility, rollout order, owner, acceptance check and rollback.
  Include deferred changes and the evidence still needed.

Keep workplace evidence private and sanitize reports before sharing. End at
STOP 6 with the proposal for the V1 owner. V1 remains a repository-only review
throughout this task.
