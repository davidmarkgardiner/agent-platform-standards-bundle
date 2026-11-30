# Start here

For the work agent. Unzip this bundle **outside** the work repository; that folder is `BUNDLE`. A person pastes one prompt below at
a time, starting with the main prompt. If you were only told to read this file, follow the main prompt.

The goal: V2 gives the same guarantees as this reference. Every agent is secure, encrypted, correctly named and on Agent Substrate, and
the docs say exactly what is deployed. Work is set up differently (AKS Istio add-on, GitOps), so
[translate](LAB-TO-WORK.md): copy the result, not the installation. [Desired state](DESIRED-STATE.md) says what done means.

## Do not disrupt what is there

These limits hold in every stage, and win over anything else in this bundle.

1. **The current repository and its branches are read-only for you.** Do not edit, move, rename, reformat or delete anything in it.
   Do not switch its branch, stash, reset, clean, rebase, or touch uncommitted work. Someone may be working there.
2. **Work in your own clone, in a different folder, on a new branch.** A worktree shares the original repository, so do not use one.
   Never commit to or push an existing branch.
3. **Add new files in one new folder** that a person agreed and that no GitOps tool or CI job picks up. Never overwrite a file.
4. **Never change an existing file on your own.** If a fix needs one, show the exact diff, why, what depends on it and the rollback.
   Change it only after its owner approves that diff, in your branch, in a merge request that a person merges.
5. **Do not touch** existing `AGENTS.md`, `CLAUDE.md`, agent settings, skills, hooks, CI, GitOps configuration, Helm values or secrets.
   Do not run `tools/rebuild/install_rules.py`: it edits some of these. You read the rules from `BUNDLE`. A person may ask for it.
6. **Never run an install, deploy, apply, attack or clean-up script from this bundle against anything but your own local cluster**,
   proven local as [Desired state](DESIRED-STATE.md#where-it-is-built) says. Elsewhere you may run only these, with output
   to a private folder outside every repository: `tools/rebuild/discover.py`, `tools/rebuild/rebuild.py` with `check`, `compare` or
   `verify`, the bundle's own checks, and the docs build in a copy of the bundle.
7. **Every work cluster is read-only for you.** Your own local throwaway cluster is yours to build and delete. On the others, only lists and reads, never a Secret's value. No apply, patch, edit, scale, restart, exec,
   port-forward, label or delete. A test call that starts an agent needs a person's yes.
8. **Pushing your branch needs a yes** from the repository owner, after checking that no CI job deploys from it.
9. **Other work stays running.** The `kagent-a2a-eval-pipeline` programs (Assay, Warden, Guard, Lookout, Overseer) and their tests
   are separate. Do not rebuild or move them.
10. **If you are not sure whether something is allowed, it is not.** Ask. If you changed something by mistake, stop, say so and do
    not try to hide or undo it on your own.

The existing repository's own instructions also apply. If they disagree with this bundle, follow the stricter one and report it.

## Main prompt: build it and prove it

> Read `BUNDLE/START-HERE.md` and obey "Do not disrupt what is there". Then read `BUNDLE/DESIRED-STATE.md`, `BUNDLE/AGENTS.md`,
> `BUNDLE/examples/golden/REFERENCE.md` and `BUNDLE/LAB-TO-WORK.md`.
>
> Record the current repository's branch, commit and `git status`. Make a new folder outside it, with your own clone on a new local
> branch, not pushed. Build the desired state there, on a throwaway local cluster: the platform, all seven agents, their security,
> encryption and naming, Substrate, and MkDocs served on this machine only.
>
> **Keep working until every DS line from DS-01 to DS-43 is proven from a clean rebuild, or is BLOCKED by something only a named
> person can give, or NEEDS V2.** Do not stop for "go" in between. Read `DESIRED-STATE.md`, "Keep working until it is done", and follow
> it. Save the evidence for each line, and keep `STATUS.md` in your folder up to date, so that the work can be picked up after a break.
>
> Then compare the current setup with the new build by reading only, and give me the gap table. Change nothing in the current
> repository or on any work cluster.
>
> Finish with: the DS table with a link to each piece of evidence, how to open the local MkDocs and map, what is blocked and by whom,
> what needs V2, the gaps ordered by risk, and proof that the current repository is exactly as you found it.

Do the reads of the current setup with prompts 1 and 2 at any time: they change nothing, and tell you what the build must fit. If no
local cluster can run on this machine, or its images cannot be pulled, say exactly what is missing. Do not use V2 instead.

## Prompt 1: look (changes nothing)

> Read `BUNDLE/START-HERE.md` and obey "Do not disrupt what is there". Then read `BUNDLE/AGENTS.md`,
> `BUNDLE/skills/align-v2-cluster/SKILL.md` and `BUNDLE/LAB-TO-WORK.md`. Keep a copy of `BUNDLE/WORK-CHECKLIST.md` in a private
> folder outside every repository, and tick it with evidence.
>
> First record the current repository's branch, commit and `git status`, and do not change them. Ask me which context is V2 and for
> its `kube-system` UID, and check it. Then do checklist sections 0 and 1 only.
>
> Show me: the map and catalog, the filled-in lab to work table, owners and tests you found, anything unhealthy, what you could not
> read, and the questions you need answered. Show that the repository is exactly as you found it. Then wait for "go".

## Prompt 2: compare (changes nothing)

> Go for checklist section 2. Compare every agent and the platform with `BUNDLE/examples/golden/REFERENCE.md` and the rules.
> One row per item: matched, gap, better than the standard, approved exception or unknown, with the file or live field on both
> sides. Where the lab and the written standard differ, follow the standard. Order the gaps by risk, each with change, owner, risk,
> test and rollback, and say whether it needs an existing file changed. Change nothing. Stop at STOP 2.

## Prompt 3: branch and build (nothing deployed)

> Go for checklist sections 3 and 4. Make your own clone in a new folder, and a new branch from the exact commit V2 is deployed
> from. Agree the branch name and the one new folder with me first, and show that no GitOps tool or CI job picks them up.
> Build V2 there as it should be: SecureAgent requests, names, authentication, tool limits, encryption, default deny, Substrate,
> prompts, pinned skills, rollout tests. Only add files. For anything that needs an existing file, give me the diff and do not make
> it. Render and validate all of it. Do not push or deploy. Show that the original repository is unchanged. Stop at STOP 3.

## Prompt 4: one change to the live V2

Use once per change, and fill in the blanks.

> Go for checklist section 5, for this one change only: `<CHANGE>`, agent `<AGENT>`, approved by `<OWNER>`. Existing files you may
> change in your branch: `<FILES OR NONE>`. Take the baseline and run the existing tests first. Prepare the merge request; a person
> merges it and GitOps applies it. Then compare, and show the allowed call, each refusal and the encryption. If anything got worse,
> prepare the revert, tell me at once and stop. Wait for "go" before the next change.

## Prompt 5: make the docs match

> Go for checklist section 6. Scan again and make the docs say exactly what is deployed, in your branch. New pages go in your
> folder. For an existing page give me the diff and wait. Planned things are marked as planned. List every difference that is left,
> with owner and date. Stop at STOP 5.

## Prompt 6: suggestions for the original platform (V1)

> V2 is accepted by `<OWNER>`. Go for checklist section 7: read V1's repository only, with no cluster access, and write the
> proposal in your private folder. Change nothing in V1. Stop at STOP 6.

## Carry on after a break

> Read `BUNDLE/START-HERE.md` and obey "Do not disrupt what is there". Read your checklist copy. Check the V2 UID, your clone's branch and
> `git status`, and that the original repository is as you recorded it. Tell me where you are, what is proven and what is next.
> Do nothing else until I say "go".
