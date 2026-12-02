# Work-agent goals for V2 rollout and V1 hardening

Use the standards bundle already in your dev pod. **V2** is the newer workplace cluster with Agent Gateway, kagent and Agent Substrate already installed. **V1** is the older cluster and its original deployment branch. Make the approved agents work securely on V2 first. Use the resulting evidence to propose how to bring V1 up to the same standard.

Follow [Start here → Do not disrupt what is there](../START-HERE.md#do-not-disrupt-what-is-there), the [V2 checklist](../WORK-CHECKLIST.md) and the [workplace translation guide](../LAB-TO-WORK.md). Start at milestone 1. At each milestone report PASS, FAIL or BLOCKED, the evidence, the next action and who owns any blocker. Respect each checklist STOP. Keep receipts private and redact tokens, secrets and sensitive data.

1. **Confirm the V2 target and baseline.** Check the owner-confirmed `kube-system` UID, the revision and path GitOps actually deploys, and the installed APIs and versions. Inventory the approved agents, MCPs, owners, callers, tool grants and current test health. Name one representative pilot that uses an MCP. Deliver the baseline and the agreed rollout scope.

2. **Prepare one secure pilot.** In your own clone and a branch outside GitOps reconciliation, render the version-matched KRO SecureAgent request for Substrate and its dedicated gVisor pool. Put each required MCP behind Agent Gateway. Check effective `AgentgatewayPolicy` caller and named-tool rules, verified TLS or Istio mTLS per hop, default-deny networking and least-privilege grants. Deliver the reviewed diff, rollout cases and rollback. Use the [golden reference](../examples/golden/REFERENCE.md) and [review gate](REVIEW-GATE.md).

3. **Deploy and prove the pilot on V2.** Have the owner approve and merge the change, then confirm GitOps reconciled the exact revision. With approved test identities, run a real task through the agent, model and intended MCP tool. Collect the expected refusals for missing credentials, the wrong caller, an ungranted tool and direct MCP access. Record per-hop encryption, actor start and suspension, and the before/after health check. Stop on regression and give the owner the rollback. Deliver a rollout receipt.

4. **Roll out the remaining approved agents.** Repeat the same GitOps and proof loop one agent at a time. Deliver a per-agent PASS or blocker with evidence, a refreshed catalog and map, and the V2 owner's acceptance before using V2 as the comparison baseline.

5. **Compare V1 with accepted V2.** Use V1's original deployed revision and owner-supplied live inventory if available. Compare equivalent agents, MCP paths, access and transport controls, runtime isolation and rollout tests. Mark live behaviour without evidence as unknown. For each gap, give the V1 file or object, V2 receipt, version differences, proposed fix, owner, test and rollback. Leave V1 changes with its owner.

6. **Give me the security and release decision.** Rank evidenced gaps and unknowns by impact and exposure. Identify the changes and proof needed before V1 production promotion, any accepted exceptions, and what can follow later. Give a clear go or hold recommendation for the exact V1 release candidate.
