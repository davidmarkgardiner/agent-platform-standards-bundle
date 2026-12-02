# Work-agent goals for V2 rollout and V1 hardening

Use the standards bundle already in your dev pod. **V2** is the newer workplace cluster with Agent Gateway, kagent and Agent Substrate already installed. **V1** is the older cluster and its original deployment branch. Deploy and prove **Sentinel, Assay and Lookout** securely on V2 first. Use the resulting evidence to propose how to bring V1 up to the same standard.

Follow [Start here → Do not disrupt what is there](../START-HERE.md#do-not-disrupt-what-is-there), the [V2 checklist](../WORK-CHECKLIST.md) and the [workplace translation guide](../LAB-TO-WORK.md). Start at milestone 1. At each milestone report PASS, FAIL or BLOCKED, the evidence, the next action and who owns any blocker. Respect each checklist STOP. Keep receipts private and redact tokens, secrets and sensitive data.

1. **Prove the V2 foundation with Hello and both MCPs.** Confirm the owner-approved `kube-system` UID and record the deployed GitOps revision, path and installed versions. Check three paths on that cluster with approved test identities.

   - **Hello → model.** Find `uk8s-platform-hello`, confirm its `ModelConfig` resolves to the approved model route, and send a greeting through Agent Gateway. Capture a completed model-backed reply. If Hello is missing, use the [Hello SecureAgent request](../examples/golden/kro/requests/hello.yaml.txt) and the approved GitOps path. Hello has no tool grants.
   - **Kubernetes MCP.** Confirm Agent Gateway routes to the approved read-only Kubernetes backend and run one permitted read against a known V2 resource.
   - **GitLab MCP.** Confirm Agent Gateway routes to the approved read-only GitLab backend and run one permitted read against an approved test project or merge request.

   Use the [MCP catalog references](../examples/golden/kro/catalog-objects.yaml.txt) and [platform prerequisites](KRO.md#platform-settings-and-prerequisites) to locate the real V2 services. Report one receipt or a named blocker for each path. Start the later agent rollout after all three pass.

2. **Prepare the shared KRO graph and pilot request.** Start with Sentinel. Check whether V2 already has a compatible `SecureAgent` graph. If it needs installation or an update, prepare the [Substrate KRO graph](../rgd/uk8s-secure-agent.yaml) for owner-reviewed GitOps. The graph must be ready before the requests reconcile. In your own clone, use these bundled requests and the [V2 settings and prerequisites](KRO.md#platform-settings-and-prerequisites) to confirm the real caller identities, model route, pinned skills image and MCP services with their owners.

   - [Sentinel request](../examples/golden/kro/requests/sentinel.yaml.txt) uses the read-only Kubernetes MCP and the triage skill.
   - [Assay request](../examples/golden/kro/requests/assay.yaml.txt) evaluates seeded faults from the supplied evidence and ships with no MCP grants.
   - [Lookout request](../examples/golden/kro/requests/lookout.yaml.txt) uses read-only Kubernetes and GitLab MCPs and the review skill.

   Render the pilot with V2 values and use the [review gate](REVIEW-GATE.md). Check the dedicated gVisor pool, Agent Gateway routing and `AgentgatewayPolicy` caller and tool grants, [encryption per hop](../examples/golden/REFERENCE.md#every-hop) and default-deny networking. Deliver the reviewed diff, rollout cases and rollback.

3. **Deploy and prove the pilot on V2.** Have the owner approve and merge the change, then confirm GitOps reconciled the exact revision. With approved test identities, run a real task through the agent, model and intended MCP tool. Collect the expected refusals for missing credentials, the wrong caller, an ungranted tool and direct MCP access. Use the [bundled rollout tests](../examples/golden/rollout-tests/rollout.yaml.txt). Record per-hop encryption, actor start and suspension, and the before/after health check. Stop on regression and give the owner the rollback. Deliver a rollout receipt.

4. **Roll out the remaining requests one agent at a time.** After the pilot passes, use the requests above to deploy and prove each of Sentinel, Assay and Lookout still awaiting rollout. Test each agent’s real task and any MCPs it is granted. Deliver a per-agent PASS or blocker with evidence, a refreshed catalog and map, and the V2 owner's acceptance before using V2 as the comparison baseline.

5. **Compare V1 with accepted V2.** Use V1's original deployed revision and owner-supplied live inventory if available. Compare equivalent agents, MCP paths, access and transport controls, runtime isolation and rollout tests. Use the [V1 worksheet](V1-HARDENING-WORKSHEET.md) and mark live behaviour without evidence as unknown. For each gap, give the V1 file or object, V2 receipt, version differences, proposed fix, owner, test and rollback. Leave V1 changes with its owner.

6. **Give me the security and release decision.** Rank evidenced gaps and unknowns by impact and exposure. Use the [production readiness gates](PRODUCTION-READINESS.md) to identify the changes and proof needed before V1 production promotion, any accepted exceptions, and what can follow later. Give a clear go or hold recommendation for the exact V1 release candidate.
