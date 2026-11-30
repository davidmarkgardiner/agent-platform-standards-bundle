# Deployment

Follow the path from an approved request to a running agent and its evidence.<br>
For an application engineer and the platform operator helping them.

![Deployment diagram from a reviewed request through catalog validation, KRO, readiness and positive and negative checks to inventory.](../images/deployment.svg)

The chart assembles the shared services. For an agent, start with the owner request. Review the owner, callers, model, tools and skill revision. KRO builds the related agent, route, worker and policy objects. The readiness check waits for the worker and an actual task result. Compare the generated inventory with deployed state after the checks.

[Add an agent](../how-to/add-agent.md) · <a href="../docs/STACK.html">Stack reference</a>

??? note "Evidence"
    `evidence/stack-proof.md` records the fresh chart run, including Helm readiness and seven agent self-tests. `rgd/uk8s-secure-agent.yaml` defines the composed resources.
