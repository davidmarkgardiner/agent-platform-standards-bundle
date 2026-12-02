# Build, deploy and verify the agents on V2

I am the platform owner. I authorize you to use the provided admin kubeconfig and run the `kubectl` commands needed to deploy, configure, test and troubleshoot this rollout directly on V2. This message is my approval for the work described below. Proceed through the milestones in order under this approval. It covers the V2 work in this prompt.

Keep all repository work local. Use a local working branch for changes and the existing local branches for comparison. Do not push anything or open a pull request.

## 1. Prove the foundation on V2

Confirm the intended V2 kubeconfig context and cluster identity before making changes. Inventory what is already installed and reuse the working components. Use the supplied admin kubeconfig explicitly for your calls. If Kubernetes returns Forbidden, check which context and identity the command used, then check the exact verb, resource and namespace with `kubectl auth can-i`. Report a blocker if the supplied credential actually lacks the required access.

- **Hello and the model:** Find or deploy `uk8s-platform-hello` using the [Hello SecureAgent request](../examples/golden/kro/requests/hello.yaml.txt). Confirm its `ModelConfig` points to the intended model and send a greeting through Agent Gateway. Capture a completed model-backed reply.
- **Kubernetes MCP:** Confirm the backend is reachable through Agent Gateway and complete one permitted read against a known V2 resource.
- **GitLab MCP:** Confirm the backend is reachable through Agent Gateway and complete one permitted read against an approved test project or merge request.

Hello has no tool grants. Test the two MCPs separately with approved test identities. Diagnose and fix missing or broken prerequisites within this rollout. Record a result for each path before moving on.

## 2. Build and deploy Sentinel

Use the [KRO graph](../rgd/uk8s-secure-agent.yaml) and [Sentinel request](../examples/golden/kro/requests/sentinel.yaml.txt). Check the installed APIs and reuse the compatible KRO graph if it is already present. Render and validate the manifests locally with the actual V2 settings, then deploy directly with `kubectl` using the admin kubeconfig.

Run a real Sentinel task and capture evidence that Sentinel itself called the permitted Kubernetes MCP tool through Agent Gateway and returned the expected result.

## 3. Deploy and verify the remaining agents one at a time

Once Sentinel passes, use its working deployment as the template. Reuse the same KRO graph and the model settings proven on V2, including the model alias, gateway route and authentication. The graph creates a namespaced `ModelConfig` for each agent with those same settings. Change the agent identity, system prompt, named tool grants and any skills called for by its card.

Start with [Assay](../examples/golden/kro/requests/assay.yaml.txt) and [Lookout](../examples/golden/kro/requests/lookout.yaml.txt), then use the [specialist cards](../docs-site/specialist-agent-cards.md) to deploy **Scout**, **Accord**, **Sift**, **Dispatch** and **Pulse**. Check the actual V2 tool inventory and approved scopes when translating a card into a local `SecureAgent` request.

Render and deploy one agent, run its real task, and record the result before starting the next. Assay should evaluate a seeded fault from supplied evidence. Lookout should complete a review with its approved read-only tools. Use each specialist card’s **First proof** for its standalone task and confirm any required MCP call came from the agent itself.

If a required MCP fails, diagnose and fix that dependency, then retest the affected agent. If the fix needs information or access you do not have, record the blocker and continue one at a time with agents that can run independently. Mark an agent ready when its task and required tools both pass. After the relevant standalone tests pass, verify the Dispatch → Scout and Pulse handoff described in the cards.

## 4. Verify the security controls

Check that the deployed agents run on Agent Substrate with their intended gVisor worker pools. Verify Agent Gateway routing and `AgentgatewayPolicy` enforcement for approved callers and named tools. Confirm the expected refusals with standard authorization tests. Check Istio mTLS or verified TLS on the applicable hops, network isolation and least-privilege access. Use the [golden reference](../examples/golden/REFERENCE.md) and [rollout tests](../examples/golden/rollout-tests/rollout.yaml.txt) for expected behaviour.

Capture a baseline before each deployment and verify that existing workloads still work afterwards. If one of your changes causes a regression, roll back that change and record what happened.

## 5. Compare V1 and V2 locally

Use `git diff` between the original V1 branch and your local V2 candidate. Tie each meaningful difference to the observed V2 result. Record the V1 gap, its security impact, the specific local change that would close it, and how to verify it. Keep V1 as the comparison target for this phase.

## 6. Report readiness

Leave the validated manifests, a short deploy and rollback record, and the V1 comparison in the local repository. Report which agents and MCP paths passed on V2, any remaining blockers, and your security and release recommendation. Keep credentials and sensitive output out of the repository.
