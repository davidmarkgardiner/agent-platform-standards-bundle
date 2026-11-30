# Source inventory

The dispositions describe the local sources available for this handoff. The original
folders and backups were read only. The [provenance register](docs/PROVENANCE.md)
records source revisions and decisions for earlier standards work.

| Source | Disposition | What came across or why it stayed out |
| --- | --- | --- |
| `direct/codex-defensive-stack` | Brought in | Managed-mesh replay, identity and production readiness guidance, real tools and stack changes. The [integration record](docs/AKS-PROOF.md) retains the disposable and production boundaries. |
| Disposable AKS proof, saved captures and peer acceptance | Brought in | Sanitized [receipts](evidence/aks-bb310db/receipts.md) and [acceptance](evidence/aks-bb310db/acceptance.md) for the exact tested commit. The original captures and local handoff bundle remain private. |
| `factory/milestones/agent-platform-standards-s15` and `s15-fix1` plus their task and base branches | Superseded | The later `s15-fix2` branch continues the offline readiness closure work. These intermediate branches remain available for provenance. |
| `factory/milestones/agent-platform-standards-s15-fix2`, its task branch and base | Left out | The unpublished close workflow includes changes to candidate snapshot handling, signal boundaries, path resolution and receipt binding. The current [readiness guidance](docs-site/readiness-close.md) describes the tools in this checkout. Reconcile and review the separate branch before importing its changes. |
| Unmerged `factory/018-t1-cite-and-check`, `factory/023-s7-fix3-t1-clarify` and `factory/agent-platform-standards-s18-base` | Left out | Task and preparation branches stay as historical alternatives. The [rules](rules/README.md), [proofs](docs-site/proof.md) and [roadmap](ROADMAP.md) describe what the published line carries. |
| `proxmox-202` reference build | Left out | The VM-specific bring-up, stage receipts and Kyverno overlays remain a separate reference. This repository uses [native admission policies](policies/admission/uk8s-admission.yaml) and its own [chart proof](evidence/stack-proof.md). Earlier Kyverno design evidence is credited in [provenance](docs/PROVENANCE.md). |
| `factory-codex-only` working copy | Left out | The local snapshot had 22 modified tracked files and three untracked entries across orchestration, launch, review and setup. Those uncommitted changes belong to the factory tooling. |
| `ideas` directory | Left out | Review prompts and critiques are exploratory input. The related accepted changes are tracked through the repository rules and roadmap. |
| Local `kagent-lab` installation scripts and `agent-factory/lab/kagent` | Left out | The earlier setup, gateway and smoke scripts are environment-specific. Use the [pinned rebuild and stack procedures](docs/CLUSTER.md) and their own evidence. |
| `kagent-lab` work bundles, `agent-platform-mkdocs` | Brought in | The [migration table](docs/MIGRATION-FROM-WORK-BUNDLE.md) lists each old page and asset, its destination, and anything held back for the owner. |
| Work-bundle traffic and encryption review, architecture stages, specialist presentations and workflow decks | Brought in | Earlier flow and identity drawings are linked from the [architecture](docs-site/architecture/overview.md), encryption is explained hop by hop, and the agent cards use the specialist decks and declared requests for context. Original materials outside the handbook remain in their source folders. |
| Other work-bundle prototypes and lab receipts | Left out | Prototype deployments, credentials, integration fixtures and receiving-environment claims retain their original scope. Earlier references already used by the standards are listed in [provenance](docs/PROVENANCE.md). |
| `substrate-aks-private` | Left out | The private upstream repository could not be inspected offline. The in-repository receipts support only the exact disposable run they record. |
| Private Mac backup of unpushed `kagent-public` work | Archived | Commits as patches and changed text files, private terms redacted; see `archive/`. |

## Archive

Later on 29 November 2026 the owner asked for all material in one branch. Sources listed above that were left out of the
standard are now packed under `archive/` (`archive/README.md`), with that index saying what was left out or redacted.
Being in the archive does not make anything supported, reviewed or proven.
