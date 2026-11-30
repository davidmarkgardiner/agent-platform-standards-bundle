# What we have built

Follow one agent request and see what the platform already does.<br>
For a new engineer, reviewer or team deciding where an agent could help. Allow about ten minutes.

## The problem

Teams need to gather the same kinds of evidence when an alert fires or a change needs review. An agent can do that first pass. The team still needs to know which system the agent can reach, whether it can change anything, who called it, and what was checked before release.

The platform puts those answers in one reviewed set of files. You can find the agent, trace its access and check the proof without guessing from its name.

![Platform overview from the solution architecture, showing team onboarding, the gateway, agent runtime, approved tools and models.](images/system-overview.svg)

## Follow a health finding

1. A detector sends Sentinel one finding, for example an application whose pods keep restarting. It sends a signed token with the request. The token identifies the caller and the service the token is for.
2. The gateway checks the token and confirms that this caller can reach Sentinel's route. A route is the address and access policy for one agent.
3. The kagent controller hands the task to a worker through Agent Substrate. Substrate runs the worker in a sandbox, an isolated environment with controlled network access.
4. Sentinel asks for events and pod information through the tool gateway. Its worker has its own identity. The gateway checks the agent and the requested tool. The Kubernetes tool server also applies its own resource permissions.
5. Sentinel uses a model through a separate HTTPS route to interpret the evidence. It returns what it found, a likely cause and a recommendation. An operator decides what to change.

[Request path](architecture/request-flow.md) · [Tool calls](architecture/tool-flow.md) · [Model calls](architecture/model-flow.md)

## Meet the agents

The chart catalog supplies seven runnable requests. The map also includes two illustrative examples. Select a card to see its job, steps, inputs and permissions. The <a href="agents/index.html">catalog</a> lists them together.

<div class="aps-cards">
<a class="aps-card" href="agents/uk8s-platform-hello.html">
<span class="aps-card__title">Platform Hello</span>
<span class="aps-card__desc">Check that an approved caller can reach an agent and get a greeting.</span>
</a>
<a class="aps-card" href="agents/uk8s-sentinel-investigator.html">
<span class="aps-card__title">Sentinel Investigator</span>
<span class="aps-card__desc">Investigate one detected cluster health finding and report evidence.</span>
</a>
<a class="aps-card" href="agents/uk8s-assay-evaluator.html">
<span class="aps-card__title">Assay Evaluator</span>
<span class="aps-card__desc">Diagnose a deliberately introduced fault before release.</span>
</a>
<a class="aps-card" href="agents/uk8s-warden-completion.html">
<span class="aps-card__title">Warden Completion</span>
<span class="aps-card__desc">Check a finished run against its record and give a pass or fail with reasons.</span>
</a>
<a class="aps-card" href="agents/uk8s-overseer-health.html">
<span class="aps-card__title">Overseer Health</span>
<span class="aps-card__desc">Investigate a fault in an agent or its dependencies and draft an issue.</span>
</a>
<a class="aps-card" href="agents/uk8s-guard-findings.html">
<span class="aps-card__title">Guard Findings</span>
<span class="aps-card__desc">Turn one findings report into a ticket draft for a person.</span>
</a>
<a class="aps-card" href="agents/uk8s-lookout-review.html">
<span class="aps-card__title">Lookout Review</span>
<span class="aps-card__desc">Review one merge request and draft an advisory note in the runnable chart catalog.</span>
</a>
<a class="aps-card" href="agents/uk8s-release-notes.html">
<span class="aps-card__title">Release Notes</span>
<span class="aps-card__desc">Summarise merged changes in the illustrative examples.</span>
</a>
<a class="aps-card" href="agents/uk8s-support-triage.html">
<span class="aps-card__title">Support Triage</span>
<span class="aps-card__desc">Read one support ticket and add a note in the illustrative examples.</span>
</a>
</div>

[See each agent's job in pictures and sequence diagrams](agents-explained.md)

## What makes it safe

The caller token opens one route. The worker has a separate identity for outbound calls. Each tool grant names the permitted operations and the tool server enforces its own permissions. The worker starts with a restricted network policy. Credentials are supplied to the platform through Secret references and the approved secret store.

Encryption is checked per connection. The public-facing lab listener uses HTTPS. The hardened chart lab uses mutual TLS, where both sides identify themselves, on the sampled gateway links to the controller and real tool servers. The runtime tunnel uses Substrate's own mutual TLS. The earlier disposable baseline controller connection uses restricted plaintext HTTP. The integrated chart defaults to mutual TLS for agent routes. Check the [hop-by-hop page](architecture/encryption.md) for callbacks, model routes and gaps.

## How a new agent gets built

Start with one narrow job, a named owner and one allowed caller. Choose a reviewed model and only the tools the job needs. Send a small declaration called a SecureAgent request through review. KRO, the Kubernetes Resource Orchestrator, turns it into the supported worker, route and policy objects. The checks catch missing references and unwanted permissions. Try one allowed task and check that a disallowed caller or tool is refused. The catalog rebuilds from the committed example manifests.

[Walk through adding an agent](how-to/add-agent.md) · <a href="skills/index.html">Pick a skill</a>

## What the lab showed

A fresh hardened chart lab ran seven authenticated tasks and verified four agents' own tool calls. Lookout read a merge request through the gateway. The same run recorded denied write and ungranted GitLab operations, and sampled mutual TLS for the two real tool servers and the controller's agent routes. Some tests were inconclusive or skipped. A separate disposable managed-mesh run covered its own earlier revision. The intended target, Entra federation, external ingress and production acceptance still need evidence.

[What is proven](proof.md) · [What changed lately](delivery/index.md) · [Glossary](glossary.md)
