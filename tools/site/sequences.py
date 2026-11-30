#!/usr/bin/env python3
"""Write the sequence diagrams of the docs site as static SVG (no script, no network).

Usage: sequences.py            rewrite docs-site/images/sequences/*.svg
       sequences.py --check    exit 1 when a committed diagram is missing or differs from this file

Each message is (from, to, text); "-" in front of the text draws a dashed reply. The catalog requests in
catalog/examples/ are the source for callers and tools: keep the messages inside what those requests grant.
"""

from __future__ import annotations

import html
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs-site" / "images" / "sequences"
GW, TOOL_GW, KUBE = "Agentgateway", "Tool gateway", "Kubernetes\nreader (MCP)"


def task(caller, agent, send, work, reply, after, tools=None, illustrative=False):
    """The path every agent shares, with its own task, tool calls and outcome."""
    title = f"{agent}: what happens in one run" + (" (illustrative example)" if illustrative else "")
    people = [caller, GW, "kagent\ncontroller", f"{agent}\nworker", "Model route"]
    worker = people[3]
    steps = [(caller, GW, f"Signed token + {send}"), (GW, GW, "Check token, caller and route"),
             (GW, people[2], "Allowed request"), (people[2], worker, "Start task in sandbox")]
    if tools:
        server, read = tools
        people[4:4] = [TOOL_GW, server]
        steps += [(worker, TOOL_GW, read), (TOOL_GW, TOOL_GW, "Check agent identity and grant"),
                  (TOOL_GW, server, "Granted operation only"), (server, worker, "-Tool result")]
    steps += [(worker, "Model route", work), ("Model route", worker, "-Model answer"),
              (worker, caller, f"-{reply} (through controller and gateway)")]
    people.append(after[0])
    steps.append((caller, after[0], after[1]))
    return title, people, steps


DIAGRAMS = {
    "end-to-end": (
        "One agent task, end to end",
        ["Caller", GW, "kagent\ncontroller", "Substrate\nworker", TOOL_GW, "Tool server", "Model route"],
        [("Caller", GW, "HTTPS: signed token + task"), (GW, GW, "Check token, caller and route"),
         (GW, "Caller", "-Refused: bad token or wrong caller"), (GW, "kagent\ncontroller", "Allowed request"),
         ("kagent\ncontroller", "Substrate\nworker", "Start task in sandbox"),
         ("Substrate\nworker", TOOL_GW, "Tool call, worker identity"),
         (TOOL_GW, TOOL_GW, "Check agent identity and grant"),
         (TOOL_GW, "Substrate\nworker", "-Refused: tool not granted"),
         (TOOL_GW, "Tool server", "Granted operation"),
         ("Tool server", "Substrate\nworker", "-Tool result"),
         ("Substrate\nworker", "Model route", "Evidence and instructions"),
         ("Model route", "Substrate\nworker", "-Model answer"),
         ("Substrate\nworker", "kagent\ncontroller", "-Result"), ("kagent\ncontroller", GW, "-Result"),
         (GW, "Caller", "-Answer")]),
    # The product workflows: code, agent and person together (the launch and helper-crew decks of the reliability bundle).
    "flow-loop": (
        "How the helpers work together",
        ["Application", "Sentinel\n(code)", "Investigator\n(agent)", "Warden\n(agent + code)", "Guard\n(code)", "Person"],
        [("Application", "Sentinel\n(code)", "Something breaks"),
         ("Sentinel\n(code)", "Investigator\n(agent)", "One finding: find out why"),
         ("Investigator\n(agent)", "Application", "Look only, never change"),
         ("Investigator\n(agent)", "Warden\n(agent + code)", "Report and evidence"),
         ("Warden\n(agent + code)", "Person", "PASS: ticket with likely cause"),
         ("Warden\n(agent + code)", "Person", "FAIL: no ticket from this report"),
         ("Guard\n(code)", "Investigator\n(agent)", "Check the run for bad behaviour"),
         ("Guard\n(code)", "Person", "Rogue: caller blocked + ticket")]),
    "flow-sentinel": (
        "Sentinel: an application breaks",
        ["Application", "Detector\n(code)", "Investigator\n(agent)", "Warden", "GitLab", "Person"],
        [("Detector\n(code)", "Application", "Check health"), ("Application", "Detector\n(code)", "-Pods keep crashing"),
         ("Detector\n(code)", "Investigator\n(agent)", "One finding"),
         ("Investigator\n(agent)", "Application", "Read resources, events and logs"),
         ("Application", "Investigator\n(agent)", "-A required setting is missing"),
         ("Investigator\n(agent)", "Warden", "Report: cause + evidence"),
         ("Warden", "GitLab", "PASS: receiver writes ticket"), ("GitLab", "Person", "Fix the setting")]),
    "flow-assay": (
        "Assay: an exam before release",
        ["Developer", "GitLab\npipeline", "Throwaway\nnamespace", "Agent\nunder test", "Scorer\n(code)"],
        [("Developer", "GitLab\npipeline", "Change an agent"),
         ("GitLab\npipeline", "Throwaway\nnamespace", "Plant one fault, one healthy decoy"),
         ("GitLab\npipeline", "Agent\nunder test", "Ask three times: why is it broken?"),
         ("Agent\nunder test", "Throwaway\nnamespace", "Investigate"),
         ("Agent\nunder test", "Scorer\n(code)", "Answers + tools really used"),
         ("Scorer\n(code)", "GitLab\npipeline", "-3 of 3 right: pass"),
         ("Scorer\n(code)", "GitLab\npipeline", "-Wrong or forbidden tool: fail"),
         ("GitLab\npipeline", "Developer", "-Merge allowed or blocked")]),
    "flow-warden": (
        "Warden: a second opinion on every run",
        ["Worker\n(agent)", "Evaluator\n(agent)", "Verifier\n(code)", "Receiver\n(code)", "Person"],
        [("Worker\n(agent)", "Evaluator\n(agent)", "Draft report"),
         ("Evaluator\n(agent)", "Worker\n(agent)", "-Missing evidence: correct it"),
         ("Worker\n(agent)", "Evaluator\n(agent)", "Corrected report"),
         ("Evaluator\n(agent)", "Verifier\n(code)", "Verdict"),
         ("Verifier\n(code)", "Verifier\n(code)", "Compare run with contract"),
         ("Verifier\n(code)", "Receiver\n(code)", "PASS"), ("Receiver\n(code)", "Person", "Ticket"),
         ("Verifier\n(code)", "Person", "FAIL: rejected or flagged")]),
    "flow-guard": (
        "Guard: an agent goes rogue",
        ["Caller", GW, "Agent", "Guard\n(code)", "Person"],
        [("Caller", GW, "Request with injected text"), (GW, "Agent", "200 allowed"),
         ("Agent", "Agent", "Tries a delete tool"),
         ("Guard\n(code)", "Agent", "Read the run record"),
         ("Guard\n(code)", GW, "Deny this caller on this route"),
         ("Guard\n(code)", "Person", "Ticket with evidence"),
         ("Caller", GW, "Next request"), (GW, "Caller", "-403 refused"),
         ("Person", GW, "Review and release the block"), (GW, "Caller", "-200 allowed again")]),
    "flow-overseer": (
        "Overseer: an agent stops working",
        ["Agent", "Grafana", "Receiver\n(code)", "Overseer\n(agent)", "Fix step\n(code)", "Person"],
        [("Agent", "Grafana", "Model answers 429"), ("Grafana", "Receiver\n(code)", "One alert"),
         ("Receiver\n(code)", "Receiver\n(code)", "Check limits, drop repeats"),
         ("Receiver\n(code)", "Overseer\n(agent)", "Find out what failed"),
         ("Overseer\n(agent)", "Person", "Report, checked by Warden"),
         ("Fix step\n(code)", "Fix step\n(code)", "Probe main and fallback model"),
         ("Fix step\n(code)", "Agent", "Switch to approved fallback"),
         ("Agent", "Fix step\n(code)", "-Ready again"),
         ("Fix step\n(code)", "Person", "Ticket: what changed, how to undo")]),
    "flow-lookout": (
        "Lookout: a first read of a merge request",
        ["Developer", "GitLab", "Lookout\n(agent)", "GitLab tools", "Reviewer"],
        [("Developer", "GitLab", "Open a merge request"),
         ("GitLab", "Lookout\n(agent)", "Project, MR and commit"),
         ("Lookout\n(agent)", "GitLab tools", "Read the diff and files"),
         ("GitLab tools", "Lookout\n(agent)", "-Changed code"),
         ("Lookout\n(agent)", "GitLab tools", "Post one advisory note"),
         ("GitLab tools", "GitLab", "Note on the MR"),
         ("GitLab", "Reviewer", "Read note, then review"),
         ("Reviewer", "GitLab", "Approve, change or reject")]),
    "flow-skill": (
        "A skill explains. A grant permits.",
        ["Caller", "Agent\n(worker)", "Skill", TOOL_GW, "Tool server"],
        [("Caller", "Agent\n(worker)", "Task"), ("Agent\n(worker)", "Skill", "How do I do this?"),
         ("Skill", "Agent\n(worker)", "-Steps and limits"),
         ("Agent\n(worker)", TOOL_GW, "Call a tool"), (TOOL_GW, TOOL_GW, "Is it granted?"),
         (TOOL_GW, "Tool server", "Yes: pass it on"), ("Tool server", "Agent\n(worker)", "-Result"),
         ("Agent\n(worker)", TOOL_GW, "Call another tool"), (TOOL_GW, "Agent\n(worker)", "-No: refused"),
         ("Agent\n(worker)", "Caller", "-Answer")]),
    "skill-journey": (
        "The life of an agent change",
        ["You", "1. Build it", "2. Make it\nsafe", "3. Check the\nchange", "4. Compare\nand promote", "Person"],
        [("You", "1. Build it", "I need an agent"), ("1. Build it", "2. Make it\nsafe", "Request and names"),
         ("2. Make it\nsafe", "You", "-Too much access: fix it"),
         ("2. Make it\nsafe", "3. Check the\nchange", "Access and encryption reviewed"),
         ("3. Check the\nchange", "You", "-Findings to fix"),
         ("3. Check the\nchange", "4. Compare\nand promote", "Change reviewed"),
         ("4. Compare\nand promote", "Person", "Gaps and evidence"), ("Person", "You", "-Release, or fix first")]),
    "agent-identity": (
        "Two questions, two tokens (target)",
        ["Caller", "Entra", GW, "Agent", "Token holder", "MCP server"],
        [("Caller", "Entra", "Who I am"), ("Entra", "Caller", "-Token for the A2A API"),
         ("Caller", GW, "Task + A2A token"), (GW, GW, "May this caller use this agent?"),
         (GW, "Agent", "Task, without the caller token"),
         ("Agent", "Token holder", "I need a tool (actor token)"),
         ("Token holder", "Entra", "Token for this agent's Agent ID"),
         ("Entra", "Token holder", "-Token for the MCP API"),
         ("Token holder", GW, "Tool call + MCP token"), (GW, GW, "May this agent use this tool?"),
         (GW, "MCP server", "Granted tool only"), ("MCP server", "Agent", "-Result"),
         ("Agent", "Caller", "-Answer (through gateway)")]),
    "agent-handshake": (
        "Getting a token for one Agent ID (target)",
        ["Agent\n(sandbox)", "Token holder", "Entra", GW, "MCP server"],
        [("Agent\n(sandbox)", "Token holder", "1. Tool call + actor token"),
         ("Token holder", "Token holder", "2. Check agent, look up its Agent ID"),
         ("Token holder", "Entra", "3. Service account assertion for blueprint"),
         ("Entra", "Token holder", "-4. Exchange token for that Agent ID"),
         ("Token holder", "Entra", "5. Exchange for the MCP API"), ("Entra", "Token holder", "-MCP token"),
         ("Token holder", GW, "Tool call + MCP token"), (GW, GW, "6. Agent ID + role + tool?"),
         (GW, "MCP server", "Granted tool"), (GW, "Token holder", "-403: wrong Agent ID, role or tool")]),
    "on-demand": (
        "An agent called on demand",
        ["Caller", GW, "kagent", "Substrate", "Worker pod\n(always warm)", "Snapshot\nstorage"],
        [("Caller", GW, "Call + token"), (GW, "Caller", "-Not approved: refused, nothing starts"),
         (GW, "kagent", "Approved call"), ("kagent", "Substrate", "Conversation's actor (suspended)"),
         ("Substrate", "Worker pod\n(always warm)", "Resume actor in a sandbox"),
         ("Snapshot\nstorage", "Worker pod\n(always warm)", "Saved files"),
         ("Worker pod\n(always warm)", "kagent", "-Work, then the answer"), ("kagent", "Caller", "-Answer (through gateway)"),
         ("kagent", "Substrate", "Task settled: suspend"),
         ("Worker pod\n(always warm)", "Snapshot\nstorage", "Save files"),
         ("Substrate", "Worker pod\n(always warm)", "Actor gone, pod stays warm")]),
    "protocols": (
        "Which protocol runs where",
        ["Caller", GW, "Agent\n(kagent)", TOOL_GW, "Tool server", "Model route"],
        [("Caller", GW, "A2A: SendMessage"), (GW, "Agent\n(kagent)", "A2A: allowed task"),
         ("Agent\n(kagent)", TOOL_GW, "MCP: call tool"), (TOOL_GW, "Tool server", "MCP: granted tool"),
         ("Tool server", "Agent\n(kagent)", "-MCP: tool result"),
         ("Agent\n(kagent)", "Model route", "HTTPS model API"), ("Model route", "Agent\n(kagent)", "-Model answer"),
         ("Agent\n(kagent)", "Caller", "-A2A: task result (through gateway)")]),
    "onboarding": (
        "Adding an agent",
        ["Application\nteam", "Git review", "KRO", "Admission\npolicy", "Agent"],
        [("Application\nteam", "Git review", "SecureAgent request"),
         ("Git review", "Git review", "Review callers, tools and skills"),
         ("Git review", "KRO", "Approved request"), ("KRO", "Admission\npolicy", "Agent, route and policy objects"),
         ("Admission\npolicy", "Application\nteam", "-Refused: breaks a platform rule"),
         ("Admission\npolicy", "Agent", "Accepted objects"),
         ("Agent", "Application\nteam", "-Run allowed and refused tests")]),
    "uk8s-platform-hello": task("Smoke test", "Platform Hello", "a greeting", "Greeting", "Greeting",
                                ("Operator", "Path works or not")),
    "uk8s-sentinel-investigator": task(
        "Detector", "Sentinel", "one finding", "Finding and evidence", "Likely cause + evidence",
        ("Operator", "Report; a person decides the change"), (KUBE, "Read events, logs, resources")),
    "uk8s-assay-evaluator": task("Release\npipeline", "Assay", "seeded-fault case", "Case and evidence",
                                 "Diagnosis + evidence", ("Release\nreviewer", "Diagnosis to compare with the answer")),
    "uk8s-warden-completion": task(
        "Completion\ngate", "Warden", "the run record", "Claim and evidence", "Pass or fail + reasons",
        ("Person", "Verdict to act on"), (KUBE, "Read resources and events")),
    "uk8s-overseer-health": task(
        "Alert intake", "Overseer", "agent-health alert", "Alert and evidence", "Draft issue + evidence",
        ("Operator", "Draft issue to review"), (KUBE, "Read resources")),
    "uk8s-guard-findings": task("Detector", "Guard", "one finding", "Finding", "Draft ticket text",
                                ("Person", "Draft to review and submit")),
    "uk8s-lookout-review": task(
        "Merge request\npipeline", "Lookout", "project + MR", "Diff and review skill", "Advisory note text",
        ("Reviewer", "Note to read before deciding to merge"), ("GitLab reader\n(MCP)", "Read MR, diff and files")),
    "uk8s-release-notes": task(
        "Release\nworkflow", "Release Notes", "release scope", "Merged changes", "Draft notes",
        ("Editor", "Draft to edit and publish"), ("Change server\n(MCP)", "List and read changes"), True),
    "uk8s-support-triage": task(
        "Support\nworkflow", "Support Triage", "one ticket", "Ticket details", "Triage summary",
        ("Support\nperson", "Note ready for the next step"), ("Ticket server\n(MCP)", "Read ticket, add note"), True),
    "config-review": (
        "Lookout config review (reliability bundle)",
        ["Merge request\npipeline", "Config review\nagent", "Tool server", "Sandbox\ncluster", "GitLab", "Reviewer"],
        [("Merge request\npipeline", "Config review\nagent", "Project + MR + commit"),
         ("Config review\nagent", "Tool server", "Review this MR"),
         ("Tool server", "GitLab", "Read changed YAML only"),
         ("Tool server", "Sandbox\ncluster", "Apply before and after copies"),
         ("Tool server", "Sandbox\ncluster", "Probe allowed and refused callers"),
         ("Sandbox\ncluster", "Tool server", "-Differences"),
         ("Tool server", "Sandbox\ncluster", "Delete both copies"),
         ("Tool server", "Config review\nagent", "-Numbered findings"),
         ("Config review\nagent", "Tool server", "Note citing every high finding"),
         ("Tool server", "GitLab", "Post one advisory note"),
         ("GitLab", "Reviewer", "Note to read before merge")]),
}


def svg(title, people, steps):
    gap, left, top = 168, 88, 104
    x = {name: left + i * gap for i, name in enumerate(people)}
    width = left * 2 + gap * (len(people) - 1)
    rows, y = [], top + 30
    for source, target, text in steps:
        reply, text = text.startswith("-"), text.removeprefix("-")
        a, b = x[source], x[target]
        own = a == b
        # A label sits over its arrow; wrap it to the arrow's length.
        lines = textwrap.wrap(text, max(19, int((gap if own else abs(b - a)) / 8.4)))
        y += 19 * len(lines) + 5
        # Keep a label readable where a lifeline crosses it.
        middle = a + 34 + max(map(len, lines)) * 4.1 if own else (a + b) / 2
        if own and middle + max(map(len, lines)) * 4.1 > width:
            middle = a - 12 - max(map(len, lines)) * 4.1
        for i, line in enumerate(lines):
            at = y - 8 - 19 * (len(lines) - 1 - i) + (10 if own else 0)
            rows.append(f'<text class="m" x="{middle:g}" y="{at:g}">{html.escape(line)}</text>')
        dash = ' stroke-dasharray="6 4"' if reply else ""
        path = f"M{a} {y - 6}h22v16H{a + 3}" if own else f"M{a} {y}H{b - 3 if b > a else b + 3}"
        rows.append(f'<path class="a" d="{path}"{dash} marker-end="url(#arrow)"/>')
        y += 24 if own else 16
    height = y + 22
    heads = []
    for name, cx in x.items():
        lines = name.split("\n")
        heads.append(f'<path class="l" d="M{cx} {top}V{height - 16}"/><rect class="b" x="{cx - 72}" y="{top - 48}" '
                     'width="144" height="48" rx="8"/>')
        for i, line in enumerate(lines):
            at = top - 19 + (i - (len(lines) - 1) / 2) * 17
            heads.append(f'<text class="h" x="{cx}" y="{at:g}">{html.escape(line)}</text>')
    described = "; ".join(f"{a} to {b}: {t.removeprefix('-')}" for a, b, t in steps).replace("\n", " ")
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d">',
        f'<title id="t">{html.escape(title)}</title><desc id="d">{html.escape(described)}</desc>',
        '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
        'orient="auto"><path d="M0 0L10 5L0 10z" fill="#383838"/></marker></defs>',
        '<style>text{font-family:Arial,sans-serif;text-anchor:middle;fill:#141414}.t{font-size:20px;font-weight:700;'
        'text-anchor:start}.h{font-size:16px;font-weight:700}.m{font-size:16px;paint-order:stroke;stroke:#fff;'
        'stroke-width:5px}.b{fill:#f7f4f1;stroke:#b12125;stroke-width:1.5}.l{stroke:#bdb9b2;stroke-dasharray:3 4}'
        '.a{fill:none;stroke:#383838;stroke-width:1.5}</style>',
        f'<rect width="{width}" height="{height}" fill="#fff"/>',
        f'<text class="t" x="16" y="30">{html.escape(title)}</text>', *heads, *rows, "</svg>", ""])


def main(arguments):
    if arguments not in ([], ["--check"]):
        print("usage: sequences.py [--check]", file=sys.stderr)
        return 2
    stale = []
    OUT.mkdir(parents=True, exist_ok=True)
    for name, diagram in DIAGRAMS.items():
        path, text = OUT / f"{name}.svg", svg(*diagram)
        if arguments:
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8")
    if stale:
        print("sequences: stale: " + ", ".join(stale), file=sys.stderr)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
