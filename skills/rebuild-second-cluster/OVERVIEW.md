## What it is for

Rebuild the agents on the second engineering cluster and prove that they are secure and working.

## When to use it

Use it at the start of every session that compares, deploys, tests or removes agents on that cluster.

## What it does

Check the cluster and branch, compare with the golden YAML, remove only the approved agent layer, deploy one agent at a time, and run the rollout tests and lockdown checks.

## What it produces

A comparison table, reviewed changes on the rebuild branch, a receipt for each agent and a list of what was not proven.

## Example request

“Run phase 1 for the second engineering cluster and show me where our agents differ from the golden reference.”
