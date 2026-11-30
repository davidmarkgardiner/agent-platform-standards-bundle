# Operator checklist

Follow the change and rollback checks for a release or incident.<br>
For operators preparing or reviewing a change.

Use this page for a Helm upgrade, an agent or permission change, or an incident. Record the environment, exact Git revision, and the person responsible for the change.

## Before a change

- [ ] Identify the last approved revision, work AKS context, and managed Istio revision. Check cluster readiness and confirm which resources GitOps and kro own.
- [ ] Review the rendered diff, chart and image pins, agent routes, and permission grants. Run the applicable repository checks and regenerate the declared agent map.
- [ ] Check whether the change affects data or CRDs. Agree on backup and recovery before applying a change that a Git revert cannot undo.
- [ ] Confirm the intended canary and what will stop rollout. Use the <a href="docs/PRODUCTION-READINESS.html">production readiness gates</a> for a receiving environment and the <a href="docs/ENTRA-AUTH-MIGRATION.html">Entra canary</a> for identity changes.

The <a href="docs/AKS-PROOF.html">AKS install block</a> is a disposable-lab
replay. It explicitly selects the weaker baseline for historical reproduction.

## Before promotion

- [ ] Confirm GitOps reconciled the expected revision. Check the workloads and compare the live map with the declared map.
- [ ] Run the Substrate readiness hooks and AKS health check. Send a fresh authenticated A2A task through the approved client route and check the expected controller mTLS peer.
- [ ] Run `scripts/stack/bindings-check.sh` for Kubernetes MCP. If permissions changed, prove the old grant is denied and the intended grant still works. Test any enabled external tool separately.
- [ ] Save sanitized health, task, transport, permission, and drift receipts against the exact revision. Obtain the required review and environment approval before promotion.

## During an incident or rollback

- [ ] Pause promotion. Record the reconciled revision, affected routes or agents, and the first failing check. Check workload readiness, gateway route status, and relevant controller logs. Use Grafana only where it has been deployed.
- [ ] Revert the change in Git to the last approved desired state and confirm reconciliation. For data or CRD changes, follow the agreed recovery procedure. For identity changes, confirm any temporary grants or trust have been revoked and check access through token expiry.
- [ ] Repeat health, one fresh authenticated task, the affected permission and transport checks, and the live map comparison. Record the restored revision and outcome before resuming promotion.
