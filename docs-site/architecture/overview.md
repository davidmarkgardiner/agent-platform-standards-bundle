# System overview

See how teams, the gateway, agents, tools and models fit together.<br>
For anyone trying to locate a component or trace who owns it.

![The service architecture from team request and policy review to the runtime, with the caller, tools, skills, model, evaluation and telemetry connections.](../images/system-overview.svg)

Application teams define the agent's job and the access it needs. The platform team supplies shared routing and runtime controls. Tool and data owners decide what operations each agent may perform. A skill tells an agent how to do a job. The gateway and the backend determine what it can actually reach.

The picture follows the layers in the [solution architecture document](sad.md). Start with the [request flow](request-flow.md), then follow [tool calls](tool-flow.md), [model calls](model-flow.md) and [transport protection](encryption.md) separately.

[Open the original interactive architecture drawing](../handbook/architecture-layers/index.html)
or the [detailed source diagrams](../handbook/architecture-layers/dice-detail.html).
Those drawings describe their original design scope.

??? note "Evidence"
    The overview is a public-safe redraw of the service, JWT, identity, catalog, evaluation and telemetry layers in the source architecture walkthrough. The <a href="../docs/MIGRATION-FROM-WORK-BUNDLE.html">migration table</a> records the source diagrams and destinations.
