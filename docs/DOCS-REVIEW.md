# Review of the previous documentation site

This page records what a new reader could find in the previous built site and the proposed page order.<br>
It is for the documentation author and the reviewer checking the redesign.

The review used the built home, navigation, agent catalog, Lookout page and skills pages before the redesign. It was a read-only inspection of the rendered HTML. A separate fresh reader will test the redesigned site.

| What a reader needs | What the previous site showed | Proposed change |
| --- | --- | --- |
| Understand the platform | The home led with repository contents and an optional managed-mesh profile. | Open with the service picture and a short “What we have built” tour. Follow one request from caller to answer. |
| Explore a topic | The visible navigation exposed many subsections and two production-readiness entries under Skills. | Use collapsed topic groups, with one link per page. Put detailed evidence and instructions in expandable sections. |
| Trace a request | The stack diagrams showed deployment or an optional profile. A reader had to assemble the ordinary request, tool, model and encryption paths from several pages. | Give the solution architecture drawing, deployment, request, tools, model, transport, observability and evaluation their own illustrated pages. |
| Understand identity | The identity material focused on the migration plan. It lacked an introductory path from caller token to tool access. | Explain caller authentication, workload identity and the handshake, then cover per-agent tool grants and the evidence boundary. |
| Pick an agent | The catalog identified agents and listed scale, model, security and tool facts. Its Lookout description combined a read-only server with an advisory write without explaining the separate paths. | Put the agent's purpose, workflow, example and limits first. Keep generated facts and make the optional and example tools explicit. |
| Use a skill | The index described triggers. Opening a skill took the reader straight into the operating instructions. | Give every skill a plain-English summary with a concrete example before the expandable instructions. |
| Find tool and model settings | Tools lived inside the agent catalog. Model settings appeared separately on individual agent pages. | Promote Tools and Model config to their own sections. Show access, limits and consumers beside the entries. |
| Find what changed | The roadmap and decisions were separate pages. Earlier delivery and workflow material was absent. | Add Delivery and updates, include the public-safe handbook material, and account for every old page and asset in the migration table. |

## Proposed menu

1. **Start here** holds the home, tour, glossary and evidence summary.
2. **Architecture** holds the system drawing and solution architecture, followed by components, deployment, request, tool, model, encryption, observability and evaluation.
3. **Authentication and security** holds caller tokens, workload identity, per-agent tool grants, isolation and the managed-profile replay notes.
4. **Agents**, **Tools**, **Skills** and **Model config** each answer one kind of catalog question.
5. **How-to** holds onboarding, consumption, operations and readiness procedures.
6. **Rules and standards** holds rules, naming and templates.
7. **Delivery and updates** holds roadmap, achievements, workflows and update history.
8. **Decisions and roadmap** holds decisions, context and migration records.
