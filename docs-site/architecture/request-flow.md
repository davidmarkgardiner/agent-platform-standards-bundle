# Request traffic flow

Follow one task from the caller to the worker and back.<br>
For anyone diagnosing where a request stopped.

![Request chain from caller through an HTTPS listener, agentgateway, kagent controller, Substrate router and sandbox worker. The result returns through the chain.](../images/request-flow.svg)

[![Sequence of one agent task with the caller check, the tool grant check, both refusals and the returned answer.](../images/sequences/end-to-end.svg)](../images/sequences/end-to-end.svg)

1. The caller sends a signed token and task to the registered HTTPS address. A separate ingress can sit in front of agentgateway.
2. Agentgateway verifies the token and checks who can call the selected route.
3. The kagent controller accepts the task and uses Substrate to dispatch it to the agent's worker.
4. The worker runs the task in its sandbox. It can reach its assigned model or tool routes under separate rules.
5. The controller reports the task result through the gateway. A returned response is one part of acceptance. Check evidence for any tool work the agent claims it did.

[Gateway authentication](../security/caller.md) · [Tool path](tool-flow.md) · [Model path](model-flow.md)

??? note "Evidence"
    `evidence/stack-proof.md` records the approved and refused front-door calls and the seven tasks in the function proof.
