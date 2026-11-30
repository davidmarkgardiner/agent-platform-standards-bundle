# Milestones

See the steps from today to the desired state, and what finishes each one.<br>
For the platform team and anyone asking what comes next.

| Milestone | What it delivers | Finished when |
| --- | --- | --- |
| **0. See it** | The live V2 cluster read, with its map and catalog published | People can click through the map, and its owners agree that it is right |
| **1. Align and harden** | V2 brought up to this standard in place, with nothing broken: names, secure YAML, authentication, encryption, everything on Substrate, everything else blocked | Every agent has a PASS receipt, and no baseline got worse. No undeclared agent or policy. The Substrate policies are set to Deny |
| **2. Show Substrate** | The agents started on demand on Substrate, in front of people | Every row of [Show it](architecture/substrate.md#show-it) has a recorded result |
| **3. Entra Agent ID** | Each agent has its own Agent ID, under a blueprint for its trust boundary | The [still to prove](security/agent-identity.md#still-to-prove) list is closed for one agent, then the rest follow |

After V2 is accepted, V1 gets written suggestions, each with a V2 receipt behind it. A person decides what to copy.

They run in this order. Entra work does not start while milestone 1 has a failed check: a new identity would hide an old gap. Two things take other people time, so ask for them now: Microsoft's answer on federating a Kubernetes service account to a blueprint, and the identity owner's approval of the blueprint boundaries.

In milestone 1 the agents sign in with the gateway JWT and Substrate actor tokens in the golden YAML. That is complete authentication, and it is what milestone 3 replaces.

[What the agents do](agents-explained.md) · [Agents on Substrate](architecture/substrate.md) · [Agent identity](security/agent-identity.md)
