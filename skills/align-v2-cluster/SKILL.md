---
name: align-v2-cluster
description: "Use when working on the live V2 platform cluster: discover what runs, keep it healthy, compare it with the standard, close the gaps in place, and update the map, catalog and docs."
---

# Align the live V2 cluster

**V2 is a working, healthy cluster.** Agents, model configs, MCP tools and tests already run on it and people use it. It is
not empty and you did not build it. You improve it in place until it matches this standard. V1 is the older engineering
cluster: you never touch it. The rules are [RBD](../../rules/rebuild.md) and [SUB](../../rules/substrate.md).

`$BUNDLE` is this bundle, `$REPO` the work repository, `$CTX` the V2 context, `$PRIVATE` a private folder outside Git.

The limits in [Start here](../../START-HERE.md) come first: the current repository is read-only, and work goes in your own clone.

## How to work

- **Look first, and believe what you find.** Something that differs from the standard may be right. Ask why before changing it.
- **What works must keep working** (RBD-008). Take a baseline before each change and compare after it.
- **One change, one agent, through Git.** GitOps applies it. No `kubectl apply`, `edit`, `patch`, `scale` or `delete`.
- **Add before you remove.** Put the new control beside the old one, prove it, then remove the old one in a later change.
- **Warn before you deny.** Admission, mesh and network policies start where they only report, if they can.
- **Never** weaken a control, delete a running agent, rename a live resource, read a Secret's value, or guess a value.
- The platform layer (AKS, DICE, kagent, Substrate, agentgateway, kro, Istio, Kyverno) is changed only by its owner. Prepare
  the merge request, the reason, the risk and the rollback, and hand it over.

Stop and report when the baseline gets worse, a person's test fails, a value or owner is missing, or a step fails twice.

| Question | Source |
| --- | --- |
| What runs here? | The scan below. Never an assumption |
| What should it look like, and how do I check it? | [how it should look](../../examples/golden/REFERENCE.md) |
| The complete YAML, the kro definition, the requests | [golden](../../examples/golden/README.md) |
| Security, mesh, encryption, names | [securing-an-agent](../securing-an-agent/SKILL.md), [istio-mesh](../istio-mesh/SKILL.md), [encryption-review](../encryption-review/SKILL.md), [naming](../naming/SKILL.md) |
| Real values, owners, approvals | People. Ask |

## Phases

Tick off the [checklist](../../WORK-CHECKLIST.md) as you go. Report after each phase and wait for "go".
The new build comes first, on a local cluster, without those waits: [desired state](../../DESIRED-STATE.md).

### 1. Discover (reads only)

Ask a person to confirm that `$CTX` is V2, by the UID of its `kube-system` namespace. Check it at the start of every session.

```bash
kubectl --context "$CTX" get namespace kube-system -o jsonpath='{.metadata.uid}'
python3 "$BUNDLE/tools/rebuild/discover.py" scan --context "$CTX" --out "$PRIVATE/scan-1"
```

Read `CATALOG.md`, open `map.html`, and keep `baseline.json`. Then find out what the scan cannot see: who owns each agent, who
calls it, which tests run and how to tell that they pass, what else is on the cluster, and where each object comes from in
`$REPO`. An `UNKNOWN` in the scan is a question, not an empty list. Report anything that looks unhealthy **before** you change
anything.

### 2. Publish the map and catalog

This is the first deliverable, and useful on its own (RBD-009). `map.html` shows each agent's system prompt: check that no prompt holds
a credential or private data before publishing, or scan again with `--no-prompts`. Copy `map.html`, `CATALOG.md` and the date into the work
MkDocs, where people can open them, after the owner agrees that the names may be shown there. Have one person click through
the map and confirm that it is right. Add owner and purpose for each agent.

### 3. Compare

First fill in [From the lab to work](../../LAB-TO-WORK.md). Work runs the AKS Istio add-on and GitOps: compare guarantees, not
installation, and never run the bundle's install scripts here.

Compare each agent with the nearest golden one, object by object, and every hop with the
[hop table](../../examples/golden/REFERENCE.md#every-hop).

```bash
python3 "$BUNDLE/tools/rebuild/rebuild.py" compare rendered/AGENT.yaml "$BUNDLE/examples/golden/kagent-1.0.1/NEAREST.yaml.txt"
```

Give every row one result: matched, gap, better than the standard, approved exception, or unknown. Propose the better ones back
to the standard. Order the gaps:

1. Anyone can call it, or it can call anything
2. Traffic in the clear
3. Not on Substrate, or outside the reviewed path
4. No test, no owner, no limit
5. Names and labels

### 4. Plan

For each gap: the change, the agent, why it is safe, what could break, how you will know, the rollback, and the owner. A live
name is not changed. Create the correctly named agent beside it, move its callers, and let its owner retire the old one.

After "go", prepare the fixes on a new branch, made from the exact commit V2 is deployed from and watched by no GitOps tool.
Build V2 there as it should be: names, encryption and security as in the plan. It reaches the cluster only through step 5.

### 5. Close the gaps, one at a time

1. `discover.py scan` into a new folder. This is the baseline.
2. Run the existing tests and the [rollout tests](../../examples/golden/rollout-tests/rollout.yaml.txt). Record the result now.
3. Merge one small change through the normal review. Wait for GitOps.
4. Run the same tests, and scan again:

   ```bash
   python3 "$BUNDLE/tools/rebuild/discover.py" compare "$PRIVATE/before/baseline.json" "$PRIVATE/after/baseline.json"
   ```

5. If anything got worse, revert the commit, confirm that it recovered, and report.
6. Show the control working: one allowed call, then the refusal, then the traffic
   ([order to check in](../../examples/golden/REFERENCE.md#the-order-to-check-in)).

Start with the agent whose owner volunteers, not the most important one. Turn mutual TLS to STRICT only after the traffic
shows that no caller is in the clear. Add a default-deny policy only with its allow rules in the same change.

### 6. Verify

`rebuild.py verify` gives the receipt for an agent that matches. It needs the
[contract](../../tools/rebuild/contract.example.json) with an empty `deleteNamespaces`. Report what it refuses.

### 7. Update

The docs say exactly what is deployed, no more. Scan again and publish the new map and catalog. Update the work MkDocs: what changed, what is proven and what is not, exceptions
with owner and expiry, and how to add an agent. Ask for the scan to run on a schedule, so that the map stays true.

### 8. Show Substrate, then Entra

[Show it](../../docs-site/architecture/substrate.md#show-it) once every agent has a receipt. Entra Agent ID comes after, and
starts with its [open questions](../../docs-site/security/agent-identity.md#still-to-prove).

### 9. What V1 could take from this

When V2 is accepted, write suggestions for V1 from V1's **repository**, with the V2 receipt behind each one, the order, and what
differs on V1 (versions, API, callers). You have no access to V1 and do not ask for it. A person decides.
