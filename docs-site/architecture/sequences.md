---
hide:
  - toc
---

# Sequence diagrams

Find the step by step order of calls for the platform and for each agent.<br>
For engineers tracing a run and reviewers checking where access is enforced.

Solid arrows are calls. Dashed arrows are replies or refusals. Allowed runs are shown unless a refusal is labelled.

## One task, end to end

[![Sequence of one agent task with both access checks and refusals.](../images/sequences/end-to-end.svg)](../images/sequences/end-to-end.svg)

## Adding an agent

[![Sequence of an agent request through review, KRO, admission and tests.](../images/sequences/onboarding.svg)](../images/sequences/onboarding.svg)

## Lookout

[![Sequence of one Lookout run.](../images/sequences/uk8s-lookout-review.svg)](../images/sequences/uk8s-lookout-review.svg)

## Assay

[![Sequence of one Assay run.](../images/sequences/uk8s-assay-evaluator.svg)](../images/sequences/uk8s-assay-evaluator.svg)

## Sentinel

[![Sequence of one Sentinel run.](../images/sequences/uk8s-sentinel-investigator.svg)](../images/sequences/uk8s-sentinel-investigator.svg)

## Overseer

[![Sequence of one Overseer run.](../images/sequences/uk8s-overseer-health.svg)](../images/sequences/uk8s-overseer-health.svg)

## Warden

[![Sequence of one Warden run.](../images/sequences/uk8s-warden-completion.svg)](../images/sequences/uk8s-warden-completion.svg)

## Guard

[![Sequence of one Guard run.](../images/sequences/uk8s-guard-findings.svg)](../images/sequences/uk8s-guard-findings.svg)

## Platform Hello

[![Sequence of one Platform Hello run.](../images/sequences/uk8s-platform-hello.svg)](../images/sequences/uk8s-platform-hello.svg)

## Release Notes (illustrative)

[![Sequence of one Release Notes (illustrative) run.](../images/sequences/uk8s-release-notes.svg)](../images/sequences/uk8s-release-notes.svg)

## Support Triage (illustrative)

[![Sequence of one Support Triage (illustrative) run.](../images/sequences/uk8s-support-triage.svg)](../images/sequences/uk8s-support-triage.svg)

## Config review (reliability bundle)

[![Sequence of one Config review (reliability bundle) run.](../images/sequences/config-review.svg)](../images/sequences/config-review.svg)

## Identity and encryption

The earlier target design has its own [identity and encryption sequences](../handbook/traffic/encryption-sequences.html): application to agent, agent to tool, and the connections to check.
