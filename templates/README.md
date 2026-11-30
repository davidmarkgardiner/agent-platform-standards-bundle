# Templates

The [secure-by-default agent template](agent/README.md) is a starting set of manifests for one new agent: its namespace,
worker pool, harness, model, tool server, Agent, network policies and mesh policies, with placeholders for every
environment value. It has not run on any cluster; its README says what each control does and what is still unknown.

Each directory under `templates/` is checked as an agent set by `tools/check_manifests.py`.

Version-specific static references: [kagent 0.9](secure-0.9/README.md) and
[kagent 1.0](secure-1.0/README.md). These are comparison fixtures, not installation instructions.

## Individual template files

### Agent resources

[agent.yaml](agent/agent.yaml), [harness.yaml](agent/harness.yaml), [istio.yaml](agent/istio.yaml), [modelconfig.yaml](agent/modelconfig.yaml), [namespace.yaml](agent/namespace.yaml), [networkpolicy.yaml](agent/networkpolicy.yaml), [remotemcpserver.yaml](agent/remotemcpserver.yaml), [workerpool.yaml](agent/workerpool.yaml).

### Static kagent 0.9 comparison fixtures

[agent.yaml](secure-0.9/agent.yaml), [gateway.yaml](secure-0.9/gateway.yaml), [istio.yaml](secure-0.9/istio.yaml), [namespace.yaml](secure-0.9/namespace.yaml), [networkpolicy.yaml](secure-0.9/networkpolicy.yaml), [release.yaml](secure-0.9/release.yaml).

### Static kagent 1.0 comparison fixtures

[agent.yaml](secure-1.0/agent.yaml), [gateway.yaml](secure-1.0/gateway.yaml), [harness.yaml](secure-1.0/harness.yaml), [istio.yaml](secure-1.0/istio.yaml), [modelconfig.yaml](secure-1.0/modelconfig.yaml), [namespace.yaml](secure-1.0/namespace.yaml), [networkpolicy.yaml](secure-1.0/networkpolicy.yaml), [release.yaml](secure-1.0/release.yaml), [remotemcpserver.yaml](secure-1.0/remotemcpserver.yaml), [workerpool.yaml](secure-1.0/workerpool.yaml).

### Stack gateway, catalog and telemetry inputs

[app-listener.yaml.tmpl](stack/app-listener.yaml.tmpl), [catalog.env.example](stack/catalog.env.example), [frontdoor.env.example](stack/frontdoor.env.example), [frontdoor.yaml.tmpl](stack/frontdoor.yaml.tmpl), [telemetry.yaml.tmpl](stack/telemetry.yaml.tmpl).
