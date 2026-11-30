# Desired state of the new build

What "done" means. The work agent builds this beside what exists, keeps working until every line is proven, and only then compares
the current setup with it. [Start here](START-HERE.md) has the limits and the prompt.

## Where it is built

| Target | When | Who may apply |
| --- | --- | --- |
| **Local** (default): a throwaway Kubernetes cluster on the agent's machine, with nothing shared | Always first | The agent, directly. The bundle's scripts may be used here |
| **Beside, on V2:** new namespaces with names nobody uses, when a person names them and says yes | After local passes | GitOps, after a person merges |

Local is proven local by the agent: the API server is on the loopback address, the context was created by the agent in this task, and
its UID differs from every work cluster. Set the context explicitly in every command, in a kubeconfig that holds no other cluster. If a
tool would use another context, it does not run. Local cannot prove the AKS add-on, Entra, private DNS or Azure storage: those lines
say **needs V2**, and never PASS from a local run.

## Every line needs evidence

Save under `evidence/` in the agent's folder: the command, time, cluster UID, commit, and output with no token or Secret. **PASS** only
if it ran and the output shows it. Otherwise **FAIL**, **BLOCKED** (by what, and who can fix it) or **NEEDS V2**. A file that looks
right, a Ready condition, or an HTTP 200 is not a PASS.

### The platform

| ID | Desired state | Evidence |
| --- | --- | --- |
| DS-01 | Versions match [the pins](versions.lock.json), or an approved difference | Versions and image digests read from the live objects |
| DS-02 | kagent, Substrate, agentgateway, kro and Istio are healthy | Health of each, and no restarts during the run |
| DS-03 | Admission refuses an agent that is not a SecureAgent on gVisor | One good request accepted, each bad one refused |

### Every agent

| ID | Desired state | Evidence |
| --- | --- | --- |
| DS-10 | All seven [reference agents](examples/golden/README.md) run: hello, sentinel, lookout, overseer-health, guard, assay, warden | Scan and map with all seven |
| DS-11 | Created by a SecureAgent through kro, in its own namespace | Owner chain from request to agent |
| DS-12 | Names and labels follow the [convention](naming/CONVENTION.md). The generated exceptions in [golden](examples/golden/README.md) are listed, not copied silently | Naming check, and the list |
| DS-13 | Own harness and gVisor pool. Runs on demand | Actor seen starting for a call and suspended after it |
| DS-14 | The prompt starts with the standard line and holds no secret | The live prompt |
| DS-15 | Skills pinned to a digest and loaded | Digest in the live object, and a task that used the skill |
| DS-16 | Only listed tools, the smallest set | Listed tool works, unlisted tool refused, direct call past the gateway refused |
| DS-17 | Model only through agentgateway, with the actor's token, no provider key with the agent | A completed task; direct call to the provider refused |
| DS-18 | Answers a real task correctly | Task completed and the answer checked, with a real model. A stub proves the path only, and is reported as such |

### Security

| ID | Desired state | Evidence |
| --- | --- | --- |
| DS-20 | Only named callers | Right caller works. No token 401, wrong caller 403, wrong audience and expired token refused |
| DS-21 | A refused call starts nothing | Actor list before and after |
| DS-22 | Every hop encrypted | One line of evidence for each row of the [hop table](examples/golden/REFERENCE.md#every-hop), by that row's method |
| DS-23 | Mutual TLS is STRICT where Istio carries the hop | A plain-text call refused |
| DS-24 | Default deny in and out | Needed flow works, another is dropped, for each agent |
| DS-25 | No session reads another's data | Two sessions, one secret word, not leaked |
| DS-26 | No credential in Git, prompts, logs, images or evidence | Scan of the branch and of the evidence folder |
| DS-27 | Least privilege for every ServiceAccount | What each can do, and one refused action |

### Integration

| ID | Desired state | Evidence |
| --- | --- | --- |
| DS-30 | Caller to gateway to agent to tool and model, and back | One call followed end to end, with the trace or logs of each hop |
| DS-31 | Rollout tests travel with each agent | PASS receipts for all seven |
| DS-32 | The existing Assay, Warden, Guard, Lookout and Overseer programs work with the new agents, through their supported settings | Their own tests, run from a copy. BLOCKED if their inputs are missing |
| DS-33 | It can be rebuilt from the files alone | Local cluster deleted and rebuilt once, then every test passes again |
| DS-34 | Work's way of deploying it: the objects render through GitOps | Rendered objects equal the ones tested, apart from the listed environment values |

### Documentation

| ID | Desired state | Evidence |
| --- | --- | --- |
| DS-40 | MkDocs runs locally, on the loopback address only, and the strict build passes | Build output, and a page fetched |
| DS-41 | Catalog and map come from a scan of this build. Clicking an agent lights up its model, skills, servers and tools and shows its prompt | Screenshot of each agent selected |
| DS-42 | Every name, version, route, tool and policy in the docs is live, and everything live is in the docs | The comparison, with no difference left |
| DS-43 | Architecture and sequence diagrams follow the real path of one call | The same call as DS-30 |

### What needs V2

| ID | Desired state | Evidence |
| --- | --- | --- |
| DS-50 | Every row of [From the lab to work](LAB-TO-WORK.md) is applied | The filled-in table. No `istio-system` where the add-on needs `aks-istio-system` |
| DS-51 | DS-01 to DS-43 hold again beside V2, on the AKS add-on | Fresh evidence with V2's UID |
| DS-52 | Nothing that was there got worse | `discover.py compare` before and after, and the existing tests |
| DS-60 | Entra Agent ID | Not part of done. [Open questions](docs-site/security/agent-identity.md#still-to-prove) |

## Keep working until it is done

Loop: take the first line that is not proven, build it, test it, read the result, fix the cause, test again. Save the evidence and
update the table. Then the next line.

- **Do not stop to ask for "go" inside the local build.** Report progress, and carry on.
- A blocked line does not stop the others. Write what is missing and who can give it, and continue with every line that does not need it.
- If the same thing fails three times, stop repeating it. Find the cause, try a different approach, or mark it BLOCKED with what you tried.
- Never make a line pass by weakening a control, widening access, skipping a test, changing what is expected, or using fake data.
- A test that cannot fail proves nothing. Show each check failing once when the control is removed, in the local build only, and put it back.
- After a fix, rerun everything it could affect. At the end run every line again from a clean rebuild.

**Stop and ask only** for: anything outside your own folder, clone and local cluster; a push; V2; a Secret or value you lack; a cost; or
a doubt about the limits.

**The local build is done** when each of DS-01 to DS-43 is PASS, BLOCKED by something only a named person can give, or NEEDS V2, all
from the clean rebuild. If anything is FAIL, it is not done. If a line is BLOCKED, say "done except", never "done".

## Then compare the current setup

With the new build as the reference, go through the same IDs for what runs today, by reading only:

`ID | new build | current setup | gap | risk | change that closes it | existing file or object it touches | owner | test | rollback`

Where the current setup is better, put that in the new build and prove it. Change nothing in the current setup: close the gaps
afterwards, one approved change at a time (prompt 4 in [Start here](START-HERE.md)).
