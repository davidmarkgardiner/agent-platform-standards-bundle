# Evaluation

See how a candidate or completed agent task is checked before someone acts on it.<br>
For release reviewers and people who rely on an agent's findings.

![Assay exercises a candidate against a deliberately seeded fault before release. Warden checks a completed task and hands a verdict to a human.](../images/evaluation.svg)

Use a task with a known expected answer to check whether an agent finds the right cause, calls only its granted tools and cites useful evidence. Include a case it should refuse. <a href="../agents/uk8s-assay-evaluator.html">Assay</a> diagnoses a deliberately introduced fault. <a href="../agents/uk8s-warden-completion.html">Warden</a> checks the outcome of a finished task against its record. Their output supports a review decision. The chart proof covers its actual task checks. A complete release workflow needs its own exact-revision record.

??? note "Evidence"
    `evidence/team-complete.md` records the lab team exercise. `evidence/stack-proof.md` records the separate chart self-tests and function checks.
