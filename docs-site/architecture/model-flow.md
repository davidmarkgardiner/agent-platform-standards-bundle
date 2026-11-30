# Model call flow

See how an agent reaches its configured model and where request limits apply.<br>
For engineers choosing a model route or tracing model errors.

![Model call from the sandbox through Substrate egress and the model gateway to the provider.](../images/model-flow.svg)

A model is the service the worker uses to interpret the task and form a response. The worker sends a request through Substrate egress to its configured HTTPS model route. The chart's gateway forwards it to the approved provider over verified TLS. Provider credentials are supplied on the gateway side. Check the <a href="../models/index.html">model catalog</a> for the route, settings and consumers. Global budgets and target-environment authorizations still need their own proof.

??? note "Evidence"
    <a href="../docs/STACK.html">Stack model path</a> · `evidence/stack-proof.md` covers the model readiness check and completed tasks. The earlier replica's separate HTTP route is documented in `evidence/http-hops.md`.
