# Components

Identify what each piece does from receiving a request to running it.<br>
For engineers who need to locate a service or understand a dependency.

![Component diagram showing gateway, kagent and KRO management, Substrate execution, cluster foundations and external dependencies.](../images/components.svg)

| Piece | Job |
| --- | --- |
| Kubernetes | Runs the controllers, policies and workers in named scopes called namespaces. |
| Agentgateway | Receives and authorizes agent and tool requests. A separate model listener controls provider access. |
| kagent | Starts tasks, selects the configured agent and tracks results. |
| Agent Substrate | Runs isolated workers, routes work to them and controls what they can reach. |
| Istio | Authenticates services and protects selected traffic with a service mesh, a layer of network proxies. |
| KRO | Turns one reviewed SecureAgent request into the related Kubernetes resources. |
| PostgreSQL | Stores platform state. |
| Catalog | Describes reviewed model routes, tool servers and skill artifacts. |

??? note "Evidence"
    <a href="../docs/STACK.html">Stack reference</a> · [Solution architecture](sad.md)
