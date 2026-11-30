# Isolation and access boundaries

Find the controls that keep an agent in its assigned scope.<br>
For platform engineers and reviewers approving an agent deployment.

An agent runs in an isolated worker and a named Kubernetes scope. NetworkPolicy limits allowed peers and ports. Admission policies check protected resource changes. Istio authenticates selected service links. The gateway checks caller and tool permissions, and the backend checks the actual resource access. Each layer needs its own test.

The chart lab exercised the service isolation around the controller, user interface and database. The controller's agent route required the lab's approved mesh identity. Internal runtime callbacks share the controller port and remain a different path. Check the [hop-by-hop inventory](../architecture/encryption.md) and the [release evidence](../proof.md) before copying these assumptions to another deployment.

??? note "Evidence"
    <a href="../docs/STACK.html">Stack controls</a> · <a href="../docs/PRODUCTION-READINESS.html">Production-readiness conditions</a> · `policies/admission/uk8s-admission.yaml` · `evidence/stack-proof.md`
