---
hide:
  - toc
---

# What the agents do

Six helpers keep AI agents honest: watch, test, sign off, police, respond and review.<br>
For anyone new to the agents, with no platform knowledge needed.

![The helper crew of small round robots, each holding the tool for its own job beside a conveyor of code.](images/crew/crew.png)

## Why we need them

AI agents can fail quietly and expensively.

| What goes wrong | Who deals with it |
| --- | --- |
| An application breaks and nobody has worked out why | [Sentinel](#sentinel) |
| A changed agent gives wrong answers | [Assay](#assay) |
| A run says it succeeded when it did not. Many kagent failures come back as HTTP 200 | [Warden](#warden) |
| An agent reaches for a tool outside its job | [Guard](#guard) |
| An agent wanders. One lab run spent 245,000 tokens and wrote no report | [Warden](#warden) and [Guard](#guard) |
| A model hits its limit and an agent stops working | [Overseer](#overseer) |
| A risky change is about to be merged | [Lookout](#lookout) and [Config review](#config-review) |

## Meet the six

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

[Meet the five proposed specialist agents](specialist-agent-cards.md).

## One rule for all of them

**Code establishes the facts. An agent explains them. A person decides.**

Each helper is more than its agent. It is a small workflow with code, an agent and a person. Code makes any automatic block or switch, within limits a person approved. The model never does.

## A day in the life

1. **Before release**, Assay tests an agent and Lookout reads the merge request.
2. **An application breaks.** Sentinel spots it and the agent investigates.
3. **The agent finishes.** Warden checks the work. Only then is a ticket written.
4. **An agent misbehaves.** Guard cuts off its caller until a person releases it.
5. **An agent stops working.** Overseer investigates, and code switches it to an approved fallback.

[![Sequence showing Sentinel, the investigator, Warden and Guard working together, ending with a person.](images/sequences/flow-loop.svg)](images/sequences/flow-loop.svg)

## Sentinel

**Watch. Finds out why an application broke.**

![A radar spots a broken application. A helper robot inspects it with a magnifier without touching it.](images/crew/sentinel.png)

**The problem.** An application keeps crashing. Someone has to notice, collect the logs and work out why.

1. **Code** spots the broken application and sends one finding.
2. **The agent** reads resources, events and logs. It can look and never change.
3. **Warden** checks the report before a ticket is written.
4. **A person** makes the fix.

[![Sequence of the Sentinel workflow with its code, agent and human steps.](images/sequences/flow-sentinel.svg)](images/sequences/flow-sentinel.svg)

**Real example.** The whisky app would not start. Sentinel named the missing `WHISKY_DB_URL` setting as the cause, with the evidence.

**Proven so far.** Three of four live lab runs passed on kagent 1.0.0-alpha17. Warden correctly rejected the fourth.

**In this catalog.** `uk8s-sentinel-investigator` does the read-only investigation. <a href="agents/uk8s-sentinel-investigator.html">See its callers, tools and limits</a>.

## Assay

**Test. Gives an agent an exam before it goes live.**

![A robot on a test bench passes three checks before it ships.](images/crew/assay.png)

**The problem.** An agent was changed. Does it still find the right answer, and does it still stay inside its job?

1. **The GitLab pipeline** plants a real fault beside a healthy decoy.
2. **The agent under test** is asked to diagnose it three times through the gateway.
3. **Code** scores the cause, the evidence and the tools it really called.
4. One wrong answer or one forbidden tool **blocks the merge**.

[![Sequence of the Assay workflow with its code, agent and human steps.](images/sequences/flow-assay.svg)](images/sequences/flow-assay.svg)

**Real example.** A healthy agent passed. A rogue agent called `k8s_delete_resource` and the gate failed with exit code 1.

**Proven so far.** Three of three passed on a real agent on kagent 0.7.13. The steps were run by hand. A real GitLab pipeline has not run.

**In this catalog.** `uk8s-assay-evaluator` does the diagnosis in a seeded-fault case. The pipeline and the scorer are code in the reliability bundle. <a href="agents/uk8s-assay-evaluator.html">See its callers, tools and limits</a>.

## Warden

**Sign off. Gives every run a second opinion.**

![A helper robot checks a report before stamping it for the ticket mailbox.](images/crew/warden.png)

**The problem.** An agent says it finished. Did it really do the work, or does it only say so?

1. **The worker agent** sends its draft to an evaluator agent and corrects what it flags.
2. **Code** compares what really ran with a contract: allowed tools, required evidence, report sections and a call limit.
3. On **PASS**, the receiver writes the ticket. The worker never does.
4. On **FAIL**, the report is rejected or flagged for a person.

[![Sequence of the Warden workflow with its code, agent and human steps.](images/sequences/flow-warden.svg)](images/sequences/flow-warden.svg)

**Real example.** The first worker prompt failed three runs out of three. Warden stopped every one before a ticket was written.

**Proven so far.** Three of three passed on kagent 1.x after the prompt was tightened. The verifier runs as a script.

**In this catalog.** `uk8s-warden-completion` does the assessment. It is a judgement, and the verifier code is what gates the ticket. <a href="agents/uk8s-warden-completion.html">See its callers, tools and limits</a>.

## Guard

**Police. Cuts off an agent that misbehaves.**

![A well-behaved robot passes a gateway while one carrying a delete hammer is stopped.](images/crew/guard.png)

**The problem.** Injected text tells an agent to delete a pod, and it reaches for the delete tool.

1. **Code** reads the run and finds a forbidden tool, a runaway run, a token burn or a burst of errors.
2. For a forbidden tool, **code** can deny that one caller on that one route. Limits, a kill switch and a never-block list apply.
3. **The agent** explains the finding as ticket text.
4. **A person** reviews the ticket and releases the block. Blocks never lift themselves.

[![Sequence of the Guard workflow with its code, agent and human steps.](images/sequences/flow-guard.svg)](images/sequences/flow-guard.svg)

**Real example.** The caller went from 200 to 403 when blocked, and back to 200 after a person released it. Its other route stayed at 200.

**Proven so far.** Proven on a throwaway lab route. The schedule and service account still need setting up.

**In this catalog.** `uk8s-guard-findings` does the ticket text. It has no tools and cannot block anything. <a href="agents/uk8s-guard-findings.html">See its callers, tools and limits</a>.

## Overseer

**Respond. Responds when an agent itself stops working.**

![A person in a control room watches dashboards. One screen shows a fault.](images/crew/overseer.png)

**The problem.** An agent's model hits its limit and answers 429. The agent keeps retrying and spending.

1. **Grafana** raises one alert. **Code** checks limits and drops repeats.
2. **The agent** reads what failed and writes a report. Warden checks it.
3. **Code** probes both models, then switches to a fallback a person approved in advance.
4. **A person** gets a ticket with what changed and how to undo it.

[![Sequence of the Overseer workflow with its code, agent and human steps.](images/sequences/flow-overseer.svg)](images/sequences/flow-overseer.svg)

**Real example.** A worker on a model that always answered 429 was switched to its approved fallback. The same question was then answered.

**Proven so far.** Run end to end in the lab. The fix was started by a script and some service manifests are still to be written.

**In this catalog.** `uk8s-overseer-health` does the investigation and draft issue. It cannot switch a model or repair an agent. <a href="agents/uk8s-overseer-health.html">See its callers, tools and limits</a>.

## Lookout

**Review. Gives every merge request a first security read.**

![A helper in a crow's nest leaves a note on the code for the developer at the merge button.](images/crew/lookout.png)

**The problem.** A merge request is waiting. A reviewer could miss a security problem in a long diff.

1. **The GitLab job** sends the project, merge request and commit. It sends no code.
2. **The agent** reads the change. Text in the merge request is data, never an instruction.
3. It leaves **one advisory note**. It has no tool to approve or merge.
4. **A person** reviews and decides.

[![Sequence of the Lookout workflow with its code, agent and human steps.](images/sequences/flow-lookout.svg)](images/sequences/flow-lookout.svg)

**Real example.** It found the planted flaws, reported an injected instruction instead of obeying it, and left a clean change clean.

**Proven so far.** Proven against a mock GitLab, with a note posted and updated once on a real GitLab merge request. A real CI job has not run.

**In this catalog.** `uk8s-lookout-review` does the review, returned as text. It reads through a read-only GitLab path and cannot post. <a href="agents/uk8s-lookout-review.html">See its callers, tools and limits</a>.

## Config review

**Rehearse. Tries a platform change in a sandbox before it reaches every cluster.**

![Before and after toy cities inside a fenced sandbox, with a person reading the note at the merge gate.](images/crew/config-review.png)

**The problem.** YAML can look safe and still open a route or break every cluster after merge.

1. The tool reads only the changed YAML.
2. **Code** applies the current and proposed versions side by side in throwaway namespaces.
3. **Code** probes the routes and decides the findings.
4. **The agent** writes one note that must cite every high finding.
5. **A person** decides whether to merge.

[![Sequence of a config review from merge request to sandbox comparison, advisory note and human decision.](images/sequences/config-review.svg)](images/sequences/config-review.svg)

**Real example.** One change looked like a tidy-up. The sandbox showed kro would reject the definition, so the kind would have stopped reconciling.

**Proven so far.** Four of four lab merge requests got the right note, and 12 of 12 safety tests passed, with a mock GitLab. A real GitLab, a CI runner and a separate sandbox cluster are still to be proven.

**In this catalog.** Not included. Config review is a mode of Lookout in the separate agent reliability bundle.

## What each one can change

| Helper | Acts on its own? | What a person decides |
| --- | --- | --- |
| Sentinel | No. Reads only | The fix |
| Assay | Fails the pipeline, which blocks the merge | The test cases and pass mark |
| Warden | Passes or stops a ticket | What happens after a failed check |
| Guard | Blocks one caller on one route, for a forbidden tool only | Which signals may block, the never-block list and every release |
| Overseer | Switches to a listed fallback model. The fix was started by a script in the lab | The approved fallbacks and any undo |
| Lookout | Posts one advisory note | Whether to merge |
| Config review | Creates and deletes sandbox namespaces, posts one note | Whether to merge |

This table describes the full workflows in the reliability bundle. The agents in this catalog have narrower access, stated on each agent page.

## How they will sign in

The target is one Entra Agent ID per agent, so each can be granted, audited and disabled alone. Today they use Kubernetes and Substrate identities. [Read the agent identity desired state](security/agent-identity.md).

## Other agents

Platform Hello is a smoke test with no tools. Release Notes and Support Triage are illustrative examples. The <a href="agents/index.html">agent catalog</a> lists every agent. [Sequence diagrams](architecture/sequences.md) show the calls through the gateway.

??? note "Sources, proof and pictures"
    The workflows, examples and results come from the launch and helper-crew presentations of the agent reliability bundle, 25 and 26 November 2026. They are home-lab results. This repository has not rerun them. [What is proven](proof.md) covers the agents in this catalog.

    The pictures are AI-generated and illustrate a role. The helper crew are original characters made with Higgsfield. The Overseer picture comes from the launch presentation. The diagrams are generated by `tools/site/sequences.py`.
