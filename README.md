# Agent Platform Standards

**Work agent: read [START-HERE.md](START-HERE.md) first.** It has the prompts, and what you must not touch.

One clone contains the rules, skills, templates, checks and agent map for a
kagent and Agent Substrate platform using Istio. The goal is to build every
agent from a reviewed contract, limit what it can reach, and show its identity,
model, skills, tool grants and evidence in the same place.
[North star](docs/NORTH-STAR.md) · [Delivery roadmap](ROADMAP.md)

**Read [the handoff](READY.md) first:** it says what has not been reviewed. Older material is in `archive/` (`archive/README.md`).

## Start here

| I want to | Open |
| --- | --- |
| Understand what is built | [Site home](docs-site/index.md), [ten-minute tour](docs-site/tour.md) and [system drawing](docs-site/architecture/overview.md) |
| Align another repository | [Work-agent prompt](WORK-AGENT-PROMPT.md), [platform requirements](docs/PLATFORM-REQUIREMENTS.md), [alignment instructions](AGENTS.md) and [handoff](READY.md) |
| Build or review an agent | [Bundle guide](BUNDLE.md), [rules](rules/README.md), [skills](skills/README.md), [templates](templates/README.md) and [agent review gate](docs/REVIEW-GATE.md) |
| Run or inspect the reference lab | [Stack runbook](docs/STACK.md), [lab setup](docs/CLUSTER.md), [agent map](docs/agent-map/README.md) and [proof boundary](docs-site/proof.md) |
| Understand the design and its sources | [Decisions](docs/DECISIONS.md), [source inventory](SOURCES.md) and [earlier handbook migration](docs/MIGRATION-FROM-WORK-BUNDLE.md) |

## Build and verify locally

The docs use Python 3.11 or later and the dependencies pinned in
[requirements-docs.txt](requirements-docs.txt). With the dependencies available,
install them in a virtual environment and build to a local output directory.

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --require-hashes -r requirements-docs.txt
bash scripts/build-docs.sh build/site
```

Open `build/site/index.html`, or serve just the built directory for local search.

```bash
python3 -m http.server 8088 --bind 127.0.0.1 --directory build/site
```

Run `bash factory/checks.sh` with the pinned docs packages and headless
Chromium. In a packaged offline export, run `bash verify-bundle.sh`. See [check and test setup](docs/FACTORY.md) and the
[tool index](tools/README.md) for the offline checks. Use the
[target production gates](docs/PRODUCTION-READINESS.md) when accepting a
deployment. Keep real settings and credentials in the receiving environment.
