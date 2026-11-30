# Work-ready handoff

## Read this first: what was checked and what was not

On 29 November 2026 the owner stopped the review loop and asked for everything in one branch. So:

- **Not reviewed in its final form.** The Codex merge had ten review rounds. Fixes made after round ten, and the whole
  documentation redesign, platform requirements, sources list and archive, have had **no independent review**. Every
  review before that was by Codex; no other vendor reviewed anything.
- **No readability test.** The planned fresh-reader test of the documentation did not run.
- **Do not run the AKS or managed-mesh install scripts against an existing or shared cluster.** Round ten found they
  could overwrite cluster-wide definitions and delete an operator's network policy. Changes were made for both and
  have not been reviewed. [Follow-ups](docs/FOLLOW-UPS.md)
- **`archive/` is history, not the standard.** Archive index (`archive/README.md`)

Use this handoff with [README](README.md) and [AGENTS.md](AGENTS.md).
The deliverable is the repository on the private remote's default
`factory/main` branch. Count only material reachable from that branch as
delivered. It was published without a final review gate.

## In this handoff

- The integrated stack, optional managed-mesh replay, Entra migration plan,
  production gates and real tool catalog. [Stack](docs/STACK.md) ·
  [Managed-mesh replay](docs/AKS-PROOF.md) · [Real tools](docs/REAL-TOOLS.md)
- A self-contained documentation site with a platform tour, architecture and
  traffic diagrams, authentication and security, separate agent, tool, skill
  and model catalogs, and the earlier delivery material. [Tour](docs-site/tour.md) ·
  [Migration coverage and owner holdbacks](docs/MIGRATION-FROM-WORK-BUNDLE.md) ·
  [Screenshots](docs/screenshots/README.md)
- A receiving-cluster requirements inventory, portable entry points,
  reachability check, and a record of the sources and their dispositions.
  [Requirements](docs/PLATFORM-REQUIREMENTS.md) · [North star](docs/NORTH-STAR.md) ·
  [Sources](SOURCES.md)

Codex did the implementation and documentation, and the merge reviews up to round ten. Claude assembled the final
branch and the archive. Imported history retains its original provenance.

## Proven in labs

- The pinned kind chart lab (Kubernetes v1.37.0) exercised Helm readiness,
  seven authenticated agents, four agents' own tool calls, real Kubernetes
  and one GitLab read. It sampled mutual TLS on the controller and the real
  tool paths. The check counts include skipped and inconclusive cases.
  [Chart receipts](evidence/stack-proof.md) · [Proof boundary](docs-site/proof.md)
- An earlier disposable AKS run recorded three readiness hooks, seven agent
  self-tests, effective tool permissions, revocation of a stale grant and one
  encrypted catalog controller sample. Codex accepted that recorded commit
  only. [Disposable acceptance](evidence/aks-bb310db/acceptance.md)

## Open and unproven

- The production release and the merged revision need their own target receipts.
  Verify the received Kubernetes APIs, admission, network policy, managed mesh
  transport, ingress, protected DNS, HTTPS skills source and effective grants.
  The explicitly enabled disposable baseline controller hop uses restricted plaintext HTTP. The integrated managed chart defaults to mutual TLS for agent routes.
  [Platform requirements](docs/PLATFORM-REQUIREMENTS.md) ·
  [Production gates](docs/PRODUCTION-READINESS.md)
- Entra issuance, federation and tenant cutover need the approved canary and
  rollback evidence. If GitLab is promoted, verify target read access, denial
  after removing the grant, and credential invalidation at the provider.
  [Identity plan](docs/ENTRA-AUTH-MIGRATION.md) · [Tool integration](docs/REAL-TOOLS.md)
- The receiving platform owner chooses deployment management and mesh
  integration. Earlier source references and binary originals flagged
  during migration stay with the owner. Separate readiness-closure work stays
  on its unmerged branch. [Migration table](docs/MIGRATION-FROM-WORK-BUNDLE.md) ·
  [Source dispositions](SOURCES.md)

## First three steps

1. Clone the private standards repository's default branch. Open [AGENTS.md](AGENTS.md)
   in the receiving repository session, build the site locally, and use the
   [platform requirements](docs/PLATFORM-REQUIREMENTS.md) to inventory the receiving
   environment without putting real values into shared files.
2. Pick one bounded, read-only task and one approved caller. Compare the
   receiving repo's naming, runtime and controls with the supported template
   and choose the corresponding model and tool grants. [Add an agent](docs-site/how-to/add-agent.md)
3. Render and review the one pilot. Run the offline standards gate, then verify
   authorized access, matched denials, identity, transport and rollback on an
   approved test target. Save the sanitized exact-revision receipts before
   requesting promotion. [Review gate](docs/REVIEW-GATE.md) · [Production gates](docs/PRODUCTION-READINESS.md)
