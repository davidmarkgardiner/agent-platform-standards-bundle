# Rebuild tools

For the [`rebuild-second-cluster` skill](../../skills/rebuild-second-cluster/SKILL.md) and the [RBD rules](../../rules/rebuild.md).

| File | What it does |
| --- | --- |
| `discover.py` | Reads a live cluster: catalog, health baseline and clickable map. `compare` shows what a change made worse |
| `rebuild.py` | `check`, `plan`, `delete`, `compare` and `verify`, each refusing what it cannot prove safe |
| `golden.py` | Renders [examples/golden](../../examples/golden/README.md) from the reviewed catalog; `--check` finds stale files |
| `rollout_test.py` | Runs in the cluster as the two rollout test Jobs |
| `install_rules.py` | Installs the role, the rules and the skills in the work repository |
| `contract.example.json` | The private contract. Copy it outside both repositories |

In the map, click an agent to light up its model config, skills, tool servers and tools, and to read its system prompt. Prompts
are in `map.html` only. Text that looks like a credential is hidden, but no pattern list catches everything: read the prompts
before publishing, or scan with `--no-prompts`.

`delete` covers whole agent namespaces and the SecureAgents that own them. An agent living in a kept namespace (for example
in `kagent`) is not deleted by it: list it and ask its owner. `plan` reads Flux and Argo CD; other reconcilers are not seen.
