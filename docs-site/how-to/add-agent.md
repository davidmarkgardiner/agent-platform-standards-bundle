# Add an agent

Turn one bounded task into a reviewed agent request and check how it behaves.<br>
For engineers who own an agent or review its configuration.

1. Tell the team what the agent will do, the evidence it should return and who can call it. Start with a read-only task.
2. Open the <a href="../templates/agent/index.html">agent template</a> and the <a href="../naming/CONVENTION.html">naming convention</a>. Use <a href="../skills/secure-agent-via-kro/SKILL.html">Secure agent via KRO</a> for the supported owner-request path. Start from the closest declared agent if it fits.
3. Pick a <a href="../models/index.html">model route</a>, the minimum [tool grants](../security/tool-grants.md) and a reviewed <a href="../skills/index.html">skill</a> if it helps. A tool request needs authorization from the resource owner.
4. Keep environment settings as placeholders in shared examples. Run the bundle and review checks described in the template and the KRO skill. Review the rendered route, worker, identity and policies before making changes on a cluster.
5. In an authorized test environment, confirm that an allowed caller gets the expected answer and that a wrong caller or ungranted tool is refused. Record the version and the result.
6. Submit the request and evidence for review. Include the agent in the declared inventory so the map can check its references. Compare the deployed state with that inventory before promotion.

??? note "Evidence and files"
    - `rgd/uk8s-secure-agent.yaml` defines the generated objects.
    - `catalog/examples/` contains runnable chart catalog requests.
    - `examples/gitops/` supplies the generated site map.
    - `scripts/verify.sh` runs the bundle checks.
