# Tool call flow

See the checks between an agent's tool request and access to the destination.<br>
For tool owners, agent authors and reviewers.

![Tool flow from sandbox worker via Substrate egress and a per-server gateway route to the tool server and backend.](../images/tool-flow.svg)

1. The worker selects an approved tool by name. Substrate egress limits the destinations it can reach.
2. The worker presents the actor token used for that tool route. Each tool server has its own hostname in the runnable chart catalog.
3. Agentgateway checks the token, the destination and the permitted operations. It connects to an enrolled tool server using Istio mutual TLS.
4. The server uses its own backend access. Kubernetes applies role-based permissions. GitLab applies the access attached to the server's approved credential.
5. The tool returns the result to the agent. A successful tool listing and a successful operation are separate checks.

<a href="../agents/tools.html">Tools people can use</a> · [Tool grants](../security/tool-grants.md)

??? note "Evidence"
    <a href="../docs/REAL-TOOLS.html">Tool integration notes</a> · `evidence/stack-proof.md`, latest chart-path rerun.
