# Per-agent tool grants

See why tool discovery, permission to call a tool and access to its data are separate checks.<br>
For tool owners, agent authors and permission reviewers.

![An owner requests exact operations. Review records the grant. The gateway checks the worker's actor token and the backend checks access to its data.](../images/tool-grants.svg)

An agent gets only the named tools in its approved request. The grant names a specific server and operation. The gateway checks the worker's actor token, route and permitted operation. The server still enforces what its backend identity can read or change. Kubernetes does this with roles and bindings. GitLab does it with the reviewed credential's permissions.

Review read and write access separately. The runnable chart's real tool servers are read-only. The illustrative Lookout review adapter can post one advisory note, and the illustrative support adapter has note and close operations. The support agent is granted the note operation only. The <a href="../agents/tools.html">tool catalog</a> identifies declared and granted operations.

??? note "Evidence"
    `examples/grant-matrix.json` records example grants. `catalog/tools.json` records runnable chart entries. The live Lookout check in `evidence/stack-proof.md` includes a successful read and matched refusals for write and ungranted operations.
