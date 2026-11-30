# Agent Platform Standards

See how this platform runs task-specific agents with controlled access to tools and data.<br>
For anyone meeting the platform for the first time.

An agent can investigate a health alert, review a change or check the result of a run. This platform gives each agent a standard way to receive a task, use an approved tool and return an answer. Teams can see the rules, examples and evidence in one place.

## What the agents do

Code establishes the facts. An agent explains them. A person decides.

<div class="aps-cards">
<a class="aps-card" href="agents-explained.html#sentinel">
<img src="images/crew/sentinel.png" alt="">
<span class="aps-card__title">Watch: Sentinel</span>
<span class="aps-card__desc">Finds out why an application broke.</span>
</a>
<a class="aps-card" href="agents-explained.html#assay">
<img src="images/crew/assay.png" alt="">
<span class="aps-card__title">Test: Assay</span>
<span class="aps-card__desc">Gives an agent an exam before it goes live.</span>
</a>
<a class="aps-card" href="agents-explained.html#warden">
<img src="images/crew/warden.png" alt="">
<span class="aps-card__title">Sign off: Warden</span>
<span class="aps-card__desc">Gives every run a second opinion.</span>
</a>
<a class="aps-card" href="agents-explained.html#guard">
<img src="images/crew/guard.png" alt="">
<span class="aps-card__title">Police: Guard</span>
<span class="aps-card__desc">Cuts off an agent that misbehaves.</span>
</a>
<a class="aps-card" href="agents-explained.html#overseer">
<img src="images/crew/overseer.png" alt="">
<span class="aps-card__title">Respond: Overseer</span>
<span class="aps-card__desc">Responds when an agent itself stops working.</span>
</a>
<a class="aps-card" href="agents-explained.html#lookout">
<img src="images/crew/lookout.png" alt="">
<span class="aps-card__title">Review: Lookout</span>
<span class="aps-card__desc">Gives every merge request a first security read.</span>
</a>
</div>

## How it fits together

![An application team submits an agent definition. Callers reach its sandbox through a gateway and the kagent controller. The sandbox uses separate approved tool and model routes.](images/system-overview.svg)

[See what the agents do](agents-explained.md){ .md-button .md-button--primary }
[Read the solution architecture (SAD)](architecture/sad.md){ .md-button }
[Take the What we have built tour](tour.md){ .md-button }

## Explore the platform

- [What the agents do](agents-explained.md) shows each job with a picture and a sequence diagram.
- [Architecture](architecture/overview.md) follows the request, tool and model paths.
- [Protocols](architecture/protocols.md) compares MCP, A2A and the user interface protocols.
- [Agents on Substrate](architecture/substrate.md) shows what starts on demand, and [Milestones](milestones.md) what comes next.
- [Agent identity: desired state](security/agent-identity.md) shows how agents should sign in with Entra Agent ID.
- [Authentication and security](security/caller.md) explains how identity and access are checked.
- <a href="agents/index.html">Agents</a>, <a href="agents/tools.html">Tools</a>, <a href="skills/index.html">Skills</a> and <a href="models/index.html">Model config</a> show what is available.
- <a href="WORK-AGENT-PROMPT.html">Adopt on an existing cluster</a> gives the receiving agent a baseline review, standards setup and pilot plan.
- [Add an agent](how-to/add-agent.md) starts with the secure template and a reviewed request.
- <a href="rules/index.html">Rules and standards</a> explains the checks.
- [Delivery and updates](delivery/index.md) shows what changed.
- <a href="docs/DECISIONS.html">Decisions</a> explains design choices.
