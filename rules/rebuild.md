# Rebuild rules

The rules for the second engineering cluster, the V2 platform. V2 is live and healthy, so the normal work is to improve it in
place with the [`align-v2-cluster` skill](../skills/align-v2-cluster/SKILL.md). A rebuild, with the
[`rebuild-second-cluster` skill](../skills/rebuild-second-cluster/SKILL.md), happens only when a person asks for one. `tools/rebuild/rebuild.py` enforces RBD-001
to RBD-004 for deletes made through it. It cannot stop another command, so the identity the agent runs as must not be
able to do more ([RBAC](../examples/golden/README.md#identity-for-the-rebuild)).

## RBD-001: Only the second engineering cluster

- **MUST:** The agent MUST work only on the cluster whose kube-system UID is in the private contract, and MUST run `rebuild.py check` with that contract before the first command of every session; the first engineering cluster and every other cluster MUST be listed as forbidden.
- **Why:** A context name can point anywhere. The UID cannot.
- **Check:** `tools/rebuild/rebuild.py` and `tests/test_rebuild.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** Kubernetes "Object Names and IDs", https://kubernetes.io/docs/concepts/overview/working-with-objects/names/, Kubernetes v1.37 documentation, checked 2026-11-30 (a UID is unique over the whole lifetime of a cluster).
- **Specialist:** Kubernetes security and encryption

## RBD-002: The platform layer is never deleted

- **MUST:** The agent MUST NOT delete, edit, scale or upgrade the AKS or DICE platform layer: the namespaces `rebuild.py` protects and every namespace the contract keeps, CRDs, kro and its definitions, kagent, Agent Substrate, agentgateway, Istio, platform model configs, tool servers, admission policies, webhooks and cluster roles. A platform problem is reported to its owner.
- **Why:** The rebuild proves the agent layer on the platform that other teams will run it on.
- **Check:** `tools/rebuild/rebuild.py` and `tests/test_rebuild.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** Kubernetes "Good practices for RBAC", https://kubernetes.io/docs/concepts/security/rbac-good-practices/, Kubernetes v1.37 documentation, checked 2026-11-27 (least privilege).
- **Specialist:** Kubernetes security and encryption

## RBD-003: A person approves the exact delete

- **MUST:** Deletes MUST go only through `rebuild.py delete` with a plan whose SHA-256 a person wrote in `kube-system/uk8s-rebuild-target`, using an identity that cannot write that ConfigMap; a namespace nobody has decided on stops the plan, and finalizers MUST NOT be removed by the agent.
- **Why:** A delete cannot be undone, and a finalizer is usually waiting for something real.
- **Check:** `tools/rebuild/rebuild.py` and `tests/test_rebuild.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** Kubernetes "Finalizers", https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/, Kubernetes v1.37 documentation, checked 2026-11-30.
- **Specialist:** Kubernetes security and encryption

## RBD-004: Work stays on its own branch

- **MUST:** Every change MUST be committed to the contract's rebuild branch; the branches the first engineering cluster runs MUST NOT be changed, merged into or force-pushed, and the second cluster's GitOps source MUST point at the rebuild branch only.
- **Why:** The first engineering cluster keeps running while the rebuild is proven.
- **Check:** `tools/rebuild/rebuild.py` and `tests/test_rebuild.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** OpenGitOps principles v1.0.0, https://opengitops.dev/, checked 2026-11-30 (desired state is versioned and pulled).
- **Specialist:** GitOps and naming

## RBD-005: Compare with the golden reference first

- **MUST:** Before writing a change, the agent MUST compare each rendered agent with its golden reference and record every row as matched, gap, approved exception or unverified; it MUST NOT weaken a control, invent a value or add a tool, caller or permission to make a row match or a test pass.
- **Why:** A difference can be a gap here, a gap in the reference, or a reason nobody wrote down. Guessing hides which.
- **Check:** `tools/rebuild/golden.py`, `tools/rebuild/rebuild.py`; Reviewer: kagent, Substrate and agentgateway
- **Status:** upstream-recommended, work-unverified
- **Source:** [Design decisions](../docs/DECISIONS.md); NIST SP 800-128, https://doi.org/10.6028/NIST.SP.800-128, checked 2026-11-30 (compare with an approved baseline).
- **Specialist:** kagent, Substrate and agentgateway

## RBD-006: A rollout carries its own tests

- **MUST:** Every agent's rollout MUST include the two rollout test Jobs, and the rollout MUST count as failed unless the approved caller completes a task over verified HTTPS and the same route refuses no token, a damaged token, another audience, plain HTTP and a valid but unapproved caller.
- **Why:** A Ready agent can still answer anyone, and HTTP 200 can carry a failed task.
- **Check:** `tools/rebuild/rollout_test.py` and `tests/test_rebuild.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** Argo CD "Resource Hooks", https://argo-cd.readthedocs.io/en/stable/user-guide/resource_hooks/, checked 2026-11-30 (a failed PostSync hook fails the sync).
- **Specialist:** kagent, Substrate and agentgateway

## RBD-007: Done means a receipt

- **MUST:** An agent MUST be reported as working only with a PASS receipt from `rebuild.py verify` for the committed revision; anything not run MUST be reported as not run, and a failed check MUST be reported, not retried until it passes.
- **Why:** The receipt is what lets somebody else decide to copy the change to the first cluster.
- **Check:** `tools/rebuild/rebuild.py` and `tests/test_rebuild.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** [Review gate](../docs/REVIEW-GATE.md); Kubernetes "Jobs", https://kubernetes.io/docs/concepts/workloads/controllers/job/, Kubernetes v1.37 documentation, checked 2026-11-30.
- **Specialist:** Kubernetes security and encryption

## RBD-008: What works keeps working

- **MUST:** Before and after every change on a live cluster the agent MUST take a baseline with `discover.py`, run the existing tests, and compare; if anything got worse it MUST revert the change through Git and report, and it MUST NOT delete, rename, scale or restart a running agent, or assume that the cluster is empty.
- **Why:** People use this cluster. A more secure agent that no longer answers is a failed change.
- **Check:** `tools/rebuild/discover.py` and `tests/test_discover.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** Google SRE Workbook "Canarying Releases", https://sre.google/workbook/canarying-releases/, checked 2026-11-30 (evaluate a change against a control before continuing).
- **Specialist:** GitOps and naming

## RBD-009: The map shows what is running

- **MUST:** The map and catalog MUST be generated from the cluster, carry the time they were read, say what could not be read, and be published where people can open them; they MUST be regenerated after every accepted change, and MUST NOT contain prompts, credentials or Secret values.
- **Why:** The map is the reference people click through to see which agents run and what they reach. A drawn one is wrong by the next change.
- **Check:** `tools/rebuild/discover.py` and `tests/test_discover.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** NIST SP 800-53 Rev. 5 CM-8 System Component Inventory, https://doi.org/10.6028/NIST.SP.800-53r5, checked 2026-11-30.
- **Specialist:** Documentation and visual design
