# Sanitized disposable AKS receipts

These receipts transcribe selected results from saved captures dated 28 November 2026.
All five captures record commit `bb310db6371ebdbff66f85005e853211773cf15b`.
The excerpts omit environment and identity values, task content, and credentials.
They document a disposable lab run at that revision. The integration head and any later
release candidate require their own evidence.

## Catalog health

The catalog capture records seven newly requested agent self-tests with status
`Passed` and ends with `25/25 health checks passed`. The health check includes
the selected route attached and resolved, and denial of unauthenticated GET
against the selected Kubernetes service. The run skipped GitLab because settings
were absent.

## Substrate readiness hooks

A saved preflight output reports `PASS AKS target, managed Istio rollout,
and Substrate certificate APIs verified`. This records the check outcome.
A separate Helm test capture records the model, tools and agent hooks returning
success. The model completed through its gateway, the Kubernetes read-only tool
check passed, and the agent completed an A2A task with a fresh tool challenge.

## Effective Kubernetes permissions

The bindings capture ends with `bindings-check: 0 failed`. It checked the expected
permissions for all seven agents. The review agent with the narrower grant could list
ConfigMaps in its approved scope. Sampled denials included Secret reads, pod creation
and deletion, pod exec, and pod listing outside the approved scope.

## Sampled catalog controller transport

An isolated catalog A2A request returned HTTP 200 with a fresh model challenge.
The gateway backend count for just that route advanced by one. Destination-side
TCP counters matched the expected application gateway workload identity and
reported `mutual_tls`.

| Counter | Increase |
| --- | ---: |
| Connections opened | 1 |
| Bytes received | 2037 |
| Bytes sent | 1416 |

This sample covers the catalog A2A hop in the optional controller profile.
The baseline controller hop, readiness path and internal callbacks were outside this sample.

## Stale grant revocation

The reader could list pods in the empty labeled fixture namespace before the
bindings reconciliation. The capture logs removal of the stale RoleBinding
and verifies its absence. A repeat permission check for the same reader
denied pod listing. The fixture namespace was cleaned up.
