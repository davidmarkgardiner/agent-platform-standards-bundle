# Follow-ups

Open at the moment the work was put into one branch (29 November 2026). Do these in small changes, each merged within a
day.

## Before any use on a real cluster

1. Independent review of the changes made after merge review round ten: the AKS install path could force-apply
   cluster-wide custom resource definitions over another release, and the GitLab step could delete an operator-managed
   NetworkPolicy by name. Prove both fixes with a test and a disposable cluster.
2. One exhaustive review of the whole merged diff. It was started and did not finish.
3. Verify the merged revision on a disposable target. The accepted AKS evidence applies to commit `bb310db` only, which
   predates every fix from the merge reviews.

## Documentation

4. Run the fresh-reader understanding test: a reader who sees only the built site answers what the platform is, the
   request path, authentication, encryption by hop, each agent's job, which tools write, each skill, how to add an
   agent, what is proven and what changed. Fix every wrong or missing answer.
5. Independent review of the redesigned pages against the sources.
6. The merge record still describes two fixed LocalDNS addresses; the installer now takes them from private settings.

## Process

7. Build the single merge queue, area claims and the stale-branch alert (factory pillar 17).
8. Split tests into tiers and run them in parallel; loosen wording and appearance checks only with the owner's yes.
