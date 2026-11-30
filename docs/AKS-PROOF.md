# Repeat the managed Istio AKS proof

Use a dedicated AKS context and a separate release candidate before a work rollout.
The [disposable lab acceptance](../evidence/aks-bb310db/acceptance.md)
and [sanitized receipts](../evidence/aks-bb310db/receipts.md) cover commit
`bb310db` only. Codex reviewed the saved captures. They cover the preflight and
readiness results on the sampled target. Confirm the exact node, mesh and
network profile for each new replay. Certificate projection on Kubernetes
1.35.9, the merged head and the production rollout still require their own
verification.

## Inputs

- An existing AKS cluster with Microsoft-managed Istio and the pinned Gateway
  API CRDs from `versions.lock.json`. Validate the target with Azure and
  Kubernetes before applying anything. The base installer checks the staged
  platform CRDs before its first write and creates missing definitions during
  release. Arrange an explicit migration with the CRD owner if a live definition
  differs.
- An HTTPS model endpoint and authorized model credential. Supply the credential
  in `MODEL_API_KEY` from the approved secret store. Keep it out of shell history,
  arguments, settings files and release evidence.
- A reserved application DNS name of the form `uk8s-<ENV_LABEL>.<DNS_SUFFIX>`.
  Set `STACK_AKS_ENV_LABEL` to the same lowercase DNS label used after `uk8s-`
  (up to 58 characters). The default is `lab`. Provide private DNS resolution
  for this name and the per-tool names from the workers and the readiness
  namespace, and approved ingress
  configuration if external application traffic is required.
- A read-only HTTPS OCI repository reachable by the installer and workers. Import
  the reviewed skills artifact under the digest in `catalog/skills.json`.
- Confirm whether the target node pools use AKS LocalDNS. For such Cilium
  targets, supply `STACK_AKS_LOCAL_DNS=1` and set
  `STACK_AKS_LOCAL_DNS_RESOLVERS` to the two verified IPv4 link-local resolvers,
  comma-separated. Use the same settings for the base and catalog. When
  disabling LocalDNS, rerun base `--only tools` and catalog `--only settings`,
  then catalog `--only worker_network`, `--only gitlab` and `--only skills` to
  retire the stack-owned resolver policies for those workloads.
- The exact managed Istio proxy image references for the selected revision.
  The admission installer verifies them using a server-side dry run through
  the selected injector and requires Deny mode. Recheck the references during
  mesh upgrades.
  If testing GitLab, use a
  separately authorized read-only credential and private settings as described
  in [REAL-TOOLS.md](REAL-TOOLS.md). Have the network policy owner review any
  existing `uk8s-gateway-real-tools-gitlab` policy before configuring GitLab.

## Install and verify

Set the target variables without embedding credentials in settings. The
`STACK_SETTINGS` file uses the model endpoint fields in
`cluster/settings.example.env`. The chart normally enables the kagent
ingress fence and controller mutual TLS. The proof block explicitly selects
the previous, weaker baseline for a disposable replay only. It checks the
disposable tag and refuses an existing catalog graph, SecureAgent requests,
agent namespaces or self-test Jobs before installation. Use a fresh catalog
for exact-revision evidence.
For the optional disposable controller mesh, read the requirements below first
and set `enable_disposable_controller_mesh=1` in the block.

```bash
(
set -euo pipefail
set +x

export STACK_AKS_CONTEXT='<AKS_CONTEXT>'
export STACK_AKS_SUBSCRIPTION='<AZURE_SUBSCRIPTION>'
export STACK_AKS_RESOURCE_GROUP='<AZURE_RESOURCE_GROUP>'
export STACK_AKS_ISTIO_REVISION='<AKS_ISTIO_REVISION>'
export STACK_SETTINGS='<STACK_SETTINGS_FILE>'
export STACK_AKS_ENV_LABEL='<ENV_LABEL>'
export STACK_APP_HOST="uk8s-${STACK_AKS_ENV_LABEL}.<DNS_SUFFIX>"
export STACK_AKS_PROXY_IMAGE_REFS='<AKS_PROXY_IMAGE_REFS>'
skills_source=external
case "$skills_source" in
  external)
    unset STACK_AKS_PROOF_SKILLS_IP
    export STACK_AKS_SKILLS_REPOSITORY='<SKILLS_OCI_REPOSITORY>'
    python3 -I scripts/stack/skills-oci.py --validate-repository "$STACK_AKS_SKILLS_REPOSITORY" || exit $?
    ;;
  disposable)
    unset STACK_AKS_SKILLS_REPOSITORY
    export STACK_AKS_PROOF_SKILLS_IP='<PROOF_SKILLS_SERVICE_IP>'
    python3 -I cluster/lib/helpers.py registry-ip "$STACK_AKS_PROOF_SKILLS_IP" || exit $?
    ;;
  *) exit 2 ;;
esac
export STACK_AKS_REQUIRE_FRESH_CATALOG=1
export STACK_AKS_DISPOSABLE_BASELINE=1
export STACK_KAGENT_FENCE=0 STACK_CONTROLLER_MTLS=0
STACK_MODEL_NAMESPACES="$(jq -er .metadata.name catalog/examples/*.json | sort -u | paste -sd, -)" || exit $?
export STACK_MODEL_NAMESPACES
AKS_NAME='<AKS_CLUSTER_NAME>'
enable_disposable_controller_mesh=0
enable_gitlab=0
export STACK_AKS_CONTROLLER_MTLS=0
gitlab_health=()

python3 -I scripts/stack/coredns.py --aks-catalog "$STACK_AKS_ENV_LABEL" "$STACK_APP_HOST" catalog/tools.json >/dev/null || exit $?
python3 scripts/stack/aks-preflight.py --context "$STACK_AKS_CONTEXT" \
  --subscription "$STACK_AKS_SUBSCRIPTION" --resource-group "$STACK_AKS_RESOURCE_GROUP" \
  --cluster "$AKS_NAME" --revision "$STACK_AKS_ISTIO_REVISION" \
  --require-disposable --require-fresh-catalog || exit $?
bash scripts/stack/up.sh --cluster "$AKS_NAME" || exit $?

for stage in settings listener kro admission skills catalog; do
  bash scripts/stack/catalog-up.sh --cluster "$AKS_NAME" --only "$stage" || exit $?
done

if [[ "$enable_gitlab" == 1 ]]; then
  : "${STACK_GITLAB_SETTINGS:?set the approved GitLab settings file}"
  export STACK_GITLAB_SETTINGS
  python3 -I scripts/real-tools/render.py gitlab-ready "$STACK_GITLAB_SETTINGS" || exit $?
  python3 scripts/stack/aks-preflight.py --context "$STACK_AKS_CONTEXT" \
    --subscription "$STACK_AKS_SUBSCRIPTION" --resource-group "$STACK_AKS_RESOURCE_GROUP" \
    --cluster "$AKS_NAME" --revision "$STACK_AKS_ISTIO_REVISION" \
    --require-owner --require-disposable || exit $?
  K=(kubectl --context "$STACK_AKS_CONTEXT")
  gitlab_ns=$("${K[@]}" get namespace uk8s-tools-gitlab --ignore-not-found -o name) || exit $?
  if [[ -z "$gitlab_ns" ]]; then
    python3 -I scripts/real-tools/render.py gitlab-namespace "$STACK_AKS_ISTIO_REVISION" \
      | "${K[@]}" apply --server-side --field-manager uk8s-stack -f - || exit $?
  fi
  gitlab_name=$(python3 -I cluster/lib/helpers.py setting "$STACK_GITLAB_SETTINGS" GITLAB_TOKEN_SECRET_NAME) || exit $?
  [[ -n "$gitlab_name" ]] || exit 2
  gitlab_existing=$("${K[@]}" -n uk8s-tools-gitlab get secret "$gitlab_name" --ignore-not-found -o name) || exit $?
  if [[ -z "$gitlab_existing" ]]; then
    read -rsp 'Approved GitLab read credential ' gitlab_credential || exit $?
    printf '\n' >&2
    [[ -n "$gitlab_credential" ]] || exit 2
    gitlab_key=token
    printf '%s' "$gitlab_credential" | "${K[@]}" -n uk8s-tools-gitlab \
      create secret generic "$gitlab_name" --from-file="$gitlab_key=/dev/stdin" || exit $?
    unset gitlab_credential
  fi
  STACK_REQUIRE_GITLAB=1 bash scripts/stack/catalog-up.sh --cluster "$AKS_NAME" --only gitlab || exit $?
  "${K[@]}" -n uk8s-tools-gitlab rollout status deployment/uk8s-gitlab-reader-mcp --timeout=10m || exit $?
  bash scripts/stack/up.sh --cluster "$AKS_NAME" --only release || exit $?
  bash scripts/stack/up.sh --cluster "$AKS_NAME" --only test || exit $?
  gitlab_health=(--require-gitlab)
fi

if [[ "$enable_disposable_controller_mesh" == 1 ]]; then
  bash scripts/stack/catalog-up.sh --cluster "$AKS_NAME" --only controller_mesh || exit $?
  export STACK_AKS_CONTROLLER_MTLS=1
  # Reconcile the graph installed above while its agent inventory is empty.
  for stage in settings listener kro admission skills catalog; do
    bash scripts/stack/catalog-up.sh --cluster "$AKS_NAME" --only "$stage" || exit $?
  done
fi

CATALOG_REQUEST=all bash scripts/stack/catalog-up.sh --cluster "$AKS_NAME" --only agent || exit $?
bash scripts/stack/catalog-up.sh --cluster "$AKS_NAME" --only bindings || exit $?
bash scripts/stack/bindings-check.sh --cluster "$AKS_NAME" || exit $?
python3 scripts/stack/aks-health.py --context "$STACK_AKS_CONTEXT" \
  --revision "$STACK_AKS_ISTIO_REVISION" --private-service "${gitlab_health[@]}" \
  --gateway-url "https://$STACK_APP_HOST/agents/uk8s-lookout-review/uk8s-lookout-review-agent/" || exit $?
)
```

For a disposable replay, the opt-in CoreDNS override and digest-pinned proof
registry are available. Select `skills_source=disposable` and a registry
ClusterIP from the actual Service CIDR. The registry is read-only, admits the atelet source
namespace/pod selector, and is restricted to an Azure resource tagged
`purpose=agent-platform-disposable-proof`. It uses the documented plaintext OCI lab
exception. The CoreDNS override also requires the verified stack owner marker
and that exact tag. Use the external HTTPS source at work. For the real ingress, rerun
health verification from the client network with the deployed URL and verify an
authenticated task through that ingress.

## Disposable catalog controller mesh

Use one operator for the optional transition in the install block. It runs
after the base and baseline catalog stages complete. Activation requires an
empty SecureAgent inventory and the exact Azure resource tag
`purpose=agent-platform-disposable-proof`. If the transition stops, keep the
inventory empty and resume from the failed stage with the settings from the
install block.
If the saved settings and installed graph differ, reconcile the catalog
before creating agents. Record the Git revision, gateway workload identity,
controller EndpointSlice and proxy state, and actual transport evidence from
the authorized requests. Use a fresh disposable cluster to return to the
baseline profile.

For transport acceptance, capture the controller proxy's Prometheus metrics on
port 15090 before and after an isolated authenticated catalog A2A task. Wait
for the proxy's TCP metrics reporting interval. Check
`istio_tcp_connections_opened_total`, `istio_tcp_received_bytes_total` and
`istio_tcp_sent_bytes_total`. Filter for `reporter="destination"`,
`connection_security_policy="mutual_tls"` and the application gateway
ServiceAccount's SPIFFE identity. An existing pooled connection can carry
the task without opening another connection. Confirm that both byte counters
advance and save the fresh task result and filtered counter deltas together.
The controller also handles plaintext runtime traffic. Aggregate HTTP
counters cannot establish the catalog route's transport.

## Evidence and release boundaries

- Save the application revision, cluster and node versions, managed mesh
  revision, and the preflight, rollout, readiness and permission results.
  Keep live names, identifiers, tokens and unrelated business content out of
  a bundle intended for broader distribution.
- The saved captures record the three Helm readiness hooks, seven authenticated
  catalog self-tests, one sampled controller mTLS hop, effective Kubernetes tool
  permissions and stale grant revocation for the disposable lab at `bb310db`.
  Replay these on the exact release candidate and commit sanitized receipts
  before using them for release acceptance. Production gates remain open.
- The configuration uses TLS for the application gateway and model calls and
  managed Istio for the MCP sidecars. The baseline controller hop on port 8083
  uses plaintext HTTP with trusted-proxy authentication and restricted network
  access. The optional controller policy covers catalog A2A paths only. Base
  readiness and internal callbacks retain their existing transport.
  A protected DNS resolver, explicit GitLab tool proof, approved external
  ingress, and exact-revision peer sign-off remain distinct release evidence.

For the work tenant identity cutover and its acceptance checks, follow the
[Entra authentication migration plan](ENTRA-AUTH-MIGRATION.md).
