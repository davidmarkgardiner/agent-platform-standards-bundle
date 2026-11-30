# Work-agent prompt for adopting the platform on an existing cluster

Use this prompt with a checked-out revision of the Agent Platform Standards
bundle and the private receiving repository. Start with a local assessment and
a proposal for a development pilot.

## Start here: the live V2 cluster

Unzip the bundle in the agent's folder. Give the agent this, with the folder, the work repository and the V2 context filled in:

> Read `BUNDLE/AGENTS.md`, then load `BUNDLE/skills/align-v2-cluster/SKILL.md` and follow it, ticking off
> `BUNDLE/WORK-CHECKLIST.md`. This is a live, healthy cluster
> with agents and tests already running. Do checklist sections 0 and 1 only: read, change nothing, and show me the map, the catalog, and
> anything unhealthy. Then wait for me to say "go".

Phase 1 needs only read access and the first row. The others are needed later, and the agent asks for each.

| # | Person | Does | Needed for |
| --- | --- | --- | --- |
| 1 | Platform owner | Confirms which context is V2 and gives its kube-system UID | Phase 1 |
| 2 | Agent owners | Say what each agent is for, who calls it, and which tests show that it works | Phases 1 and 2 |
| 3 | Information owner | Agrees that agent, model and tool names may be shown in the work MkDocs | Phase 2 |
| 4 | Repository owner | Creates the branch, reviews and commits the output of `tools/rebuild/install_rules.py REPO --branch BRANCH --write` | Phase 3 |
| 5 | Gateway and identity owners | Give issuers, JWKS, audiences and callers, and a caller for the rollout tests | Phase 5 |
| 6 | Platform owner | Owns platform changes: mesh, admission, gateway, network. Installs `policies/admission/uk8s-substrate-only.yaml` as warnings first | Phase 5 |
| 7 | Platform owner | Fills [the contract](tools/rebuild/contract.example.json) with an empty `deleteNamespaces`, and creates the marker ConfigMap `kube-system/uk8s-rebuild-target` (`clusterUid`, `purpose: second-engineering`, `expires`) | Phase 6 |
| 8 | Storage owner | Says how snapshots are encrypted, who can read them and how long they stay | Phase 5 |

The order is in the [milestones](docs-site/milestones.md): align and harden, show Substrate, then Entra. V1 gets suggestions
after V2 is accepted. A rebuild is not part of this: it has its own [skill](skills/rebuild-second-cluster/SKILL.md), and a person
must ask for it. The sections below are the general adoption guide. Where they differ, the skill and the RBD rules win.

## 1. Establish the baseline

1. Read both repositories' applicable `AGENTS.md` instructions. Record the
   bundle commit, receiving branch and commit, and any uncommitted changes.
   Identify the GitOps source path, reconciler, environment overlays, and owners
   of platform, identity, tool, and release controls.
2. Start with the system overview at `docs-site/architecture/overview.md`.
   Follow the caller, tool and model flows. Read the
   [platform requirements](docs/PLATFORM-REQUIREMENTS.md), the
   [production-readiness skill](skills/production-readiness/SKILL.md), and the
   [stack reference](docs/STACK.md).
3. Inventory the rendered APIs, version and image pins, Gateway API routes,
   Istio revision and identities, KRO graph, kagent and Substrate, network policy
   enforcement, admission, certificate projection, storage and Secret references.
   For each existing agent, map its owner, callers, skill sources, model route,
   effective tool operations and ownership of the generated resources. Record
   where the declarations and observed state diverge. Before any live reads,
   obtain the approved context, read scope and private evidence location.
4. Classify each requirement as matched, gap, approved exception, or unverified.
   Include the rule ID, evidence at the reviewed revision, corrective change,
   owner and test needed to close it. Use the known local lab and
   [disposable AKS acceptance](evidence/aks-bb310db/acceptance.md) as references.
   The disposable AKS receipt covers its recorded revision and sampled paths.
   Mark workplace controls `work-unverified` until supported by target evidence.

## 2. Run the offline comparison

From the bundle root, use physical absolute paths without symlink components
(`pwd -P` resolves an existing directory). Set `TARGET` to the committed GitOps subtree containing
the chart pin and relevant manifests. Set `OUT` to a newly created private directory
outside the target. Set `DEV_COPY` to a new local path outside the target
repository and all watched GitOps paths. Preserve the original checkout. The
bundle’s `examples/gitops/` is the documentation and agent map fixture. Use
the real chart pin from the receiving repo for readiness comparison.

```sh
python3 tools/readiness/compare.py "$TARGET"
python3 tools/readiness/scan.py "$TARGET" --close-gaps --out "$OUT"
python3 tools/readiness/close.py "$TARGET" "$OUT/gap-report.json" > "$OUT/close-plan.json"
# With local apply authority only
python3 tools/readiness/close.py "$TARGET" "$OUT/gap-report.json" --dev-copy "$DEV_COPY" > "$OUT/close-result.json"
```

Capture each exit code. Exit 1 from scan or close can carry actionable findings.
Stop the affected operation on exit 2. Use the report from this run only. Use the same local denylist with both tools
if one is available. For an applied subtree, rescan the corresponding subtree
in the dev copy and review every diff and its offline check.

## 3. Make the standards discoverable in the receiving repo

- Propose a small private branch with a pinned source commit for the applicable
  rules, naming convention, templates, skills and the checkers they reference.
  Review the dependency paths before choosing what to vendor or reference.
  Record the pin, installed paths, refresh procedure and owner.
- Add pointers and exact local review commands to the existing root
  `AGENTS.md`. Preserve existing instructions and add subtree instructions
  only where the receiving repo needs a different scope. Register the selected
  coding-agent skills in the receiving provider's supported repository location.
  Verify discovery from a fresh agent session using one naming decision and one
  agent-change review. Runtime skill artifacts are approved catalog inputs with
  their own immutable references.
- Map naming, schema and manifest checks, security review, admission, gateway
  policy and declared/live drift to their enforcement points. Inspect actual path
  coverage, required statuses, and the GitOps reconciliation path. In this bundle,
  the agent review workflow is path-filtered and its advisory review can fail
  without failing the workflow. Check the receiving branch and its required
  status configuration before claiming enforcement. Include catalog, policies,
  shared templates and overlays in the proposed coverage. Confirm that the
  required check and policy code itself has protected ownership.
- Review each proposed correction in the dev copy. Preserve the receiving
  team's release process and keep private endpoints, credentials, and receipts
  in approved storage.

## 4. Prepare one read-only development pilot

Choose one named owner, test namespace, approved caller and deterministic task.
Use the [KRO composition skill](skills/secure-agent-via-kro/SKILL.md) for the
installed API. As a proposal, adapt `catalog/examples/overseer-health.json` to
summarize a synthetic health fixture. The example pairs
`uk8s-cluster-health-triage` with the `general` model profile and only
`k8s_get_resources` from `kubernetes-readonly`. Confirm each input with its
owner and verify that effective backend RBAC restricts reads to the approved
resources. Verify the derived caller audience for the pilot name. Inventory
any generated platform dependencies, including the skills reader, separately
from application tool grants. Treat the example values as placeholders pending target selection.

For the chart catalog path, validate catalog inputs and render the adapted JSON
request with `python3 tools/catalog/render.py request "$REQUEST" --settings "$KRO_SETTINGS"`.
Use the renderer and request format supported by the installed graph for any
other profile. The chart catalog needs a platform-owner-approved grant for the
new agent name. Plan graph and admission changes as a platform rollout if the
catalog fingerprint changes. [Catalog contract](catalog/README.md)

Prepare the rendered candidate and test matrix. Any live pilot needs separate
authorization for the named development context, identity, allowed operations,
change window and rollback owner. Use the target's reviewed GitOps path and
leave the disposable cluster installers out of the adoption procedure.

| Check | Acceptance evidence |
| --- | --- |
| Composition | Candidate reconciles, the expected objects have the intended owner, and the SecureAgent readiness and self-test pass. |
| Usable path | The approved caller completes the task, with evidence of the intended skill version, model route and permitted tool operation. |
| Isolation | An approved control identity with no grant is refused by the agent route, and the pilot actor is refused an ungranted operation and out-of-scope resources. Record enforcement layer and outcome. |
| Transport | Observe peer identity and transport protection for each used hop, including ingress, agent, MCP, model, and any storage or callback paths in scope. Record any missing sample and compare with the [production gates](docs/PRODUCTION-READINESS.md). |
| Drift and rollback | Compare the reconciled revision and declared/live map. Revert via the approved GitOps path if a gate fails, verify temporary access is revoked, and repeat affected health and access checks. |

## Return to the owner

Use the [analyst report template](skills/production-readiness/ANALYST-REPORT.md).
Return the two input revisions, environment scope, baseline and gap table,
scan and check outcomes, proposed or applied development diff, skill-discovery
evidence, pilot and rollback plans, and owners for each remaining gate. Label
pending target checks explicitly. End with a decision on whether the development
candidate is ready for owner review and list the evidence required for promotion.
