#!/usr/bin/env bash
# scripts/stack/up.sh: The platform owner's Layer 1 from nothing through the uk8s-agent-stack Helm chart, then its readiness tests
# (STACK-06). One script: a fresh kind cluster, Gateway API, Istio, every chart prerequisite (Substrate signer pools and
# CAs, PostgreSQL with client certificates, RustFS credentials, the gateway TLS certificate, the model key Secret, the
# readiness token), the release, the catalog's read-only tool server, and "helm test" with its three hooks.
#
# Usage: scripts/stack/up.sh --cluster NAME [--from STEP | --only STEP]
# Steps: preflight cluster gateway-api istio prereqs release tools test
# Environment: MODEL_API_KEY (the model key: read once here, sent to the cluster on stdin, never an argument, a file or
#   a log), STACK_SETTINGS (the cluster settings file format, cluster/settings.example.env: MODEL_HOST, MODEL_PORT,
#   MODEL_PATH_PREFIX, MODEL_NAME, NODE_DNS_SERVERS; default ~/.config/agent-platform-standards/cluster-settings.env),
#   STACK_HELM_ARCHIVES (optional directory of the eight pinned chart archives; pulled when absent),
#   STACK_MODEL_NAMESPACES (comma-separated agent namespaces admitted to the model route besides the readiness agent),
#   STACK_GITLAB_SETTINGS (optional real-tools settings file; when it configures GitLab, the gitlab-readonly catalog
#   entry is readiness-tested too, else it is skipped cleanly: STACK-14), STACK_KAGENT_FENCE and STACK_CONTROLLER_MTLS
#   (default 1: the kagent fence and the app listener to controller mutual TLS, STACK-15 and STACK-16; 0 turns one off).
# Every kubectl and helm call names context kind-NAME. Never runs against kind-kagent-lab or a cluster it did not create.
# Exit codes: 0 stack installed and helm test passed, 1 a step failed, 2 usage.
set -euo pipefail
HERE=$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
ROOT=$(CDPATH='' cd -- "$HERE/../.." && pwd -P)
LOCK="$ROOT/versions.lock.json"
HELP="$ROOT/cluster/lib/helpers.py"
STEPS=(preflight cluster gateway-api istio prereqs release tools test)
MIN_CREATE_GIB=8
MIN_STEP_GIB=5
# Pod readiness waits include image pulls: a cold cache on a slow disk needs minutes (docs/CLUSTER.md, cold proof).
ROLLOUT_TIMEOUT=${ROLLOUT_TIMEOUT:-600s}
GATEWAY_HOST=uk8s-stack-gateway.ate-system.svc.cluster.local
TOOLS_HOST=uk8s-stack-tools.ate-system.svc.cluster.local
PYTHON_IMAGE=docker.io/library/python:3.14.10-alpine3.23@sha256:f6a7dec95e6205059dccfcb07faca3ca38729ea35df01231caf1d127bacedec8

die() { printf 'stack: FATAL %s\n' "$*" >&2; exit 1; }
say() { printf 'stack: %s\n' "$*"; }
usage() { sed -n '7,16p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

set +x
export -n model_key
model_key=${MODEL_API_KEY-}
unset MODEL_API_KEY OPENAI_API_KEY

cluster='' from='' only=''
while (($#)); do
  case $1 in
    --cluster) cluster=${2-}; shift 2 || { usage >&2; exit 2; } ;;
    --from) from=${2-}; shift 2 || { usage >&2; exit 2; } ;;
    --only) only=${2-}; shift 2 || { usage >&2; exit 2; } ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'stack: unknown argument: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done
[[ "$cluster" =~ ^[a-z0-9]([a-z0-9-]{0,30}[a-z0-9])?$ ]] || { echo "stack: --cluster NAME is required (lowercase, max 32)" >&2; exit 2; }
# The shared workbench is never a target of this script.
[[ "$cluster" != kagent-lab ]] || { echo "stack: refusing kagent-lab: this script builds a fresh cluster only" >&2; exit 2; }
[[ -z "$from" || -z "$only" ]] || { echo "stack: use --from or --only, not both" >&2; exit 2; }
for s in "$from" "$only"; do
  [[ -z "$s" || " ${STEPS[*]} " == *" $s "* ]] || { echo "stack: unknown step: $s (steps: ${STEPS[*]})" >&2; exit 2; }
done
aks_context=${STACK_AKS_CONTEXT:-}
CTX="${aks_context:-kind-$cluster}"
istio_namespace=istio-system
if [[ -n "$aks_context" ]]; then
  istio_namespace=aks-istio-system
  [[ "$CTX" != kind-* ]] || die "AKS profile requires an AKS kubeconfig context"
fi
K=(kubectl --context "$CTX")
H=(helm --kube-context "$CTX")
SETTINGS=${STACK_SETTINGS:-${XDG_CONFIG_HOME:-$HOME/.config}/agent-platform-standards/cluster-settings.env}
setting() { python3 -I "$HELP" setting "$SETTINGS" "$@"; }
pin() { python3 -I "$HELP" pin "$LOCK" "$@"; }

python3 -I "$HELP" private-state "${TMPDIR:-/tmp}" "$ROOT" || die "temporary directory must be outside the repository"
work=$(mktemp -d)
work=$(realpath -- "$work")
chmod 700 "$work"
trap 'rm -rf -- "$work"' EXIT

planned=()
started=$([[ -z "$from" && -z "$only" ]] && echo 1 || echo 0)
for s in "${STEPS[@]:1}"; do
  [[ "$s" == "$from" ]] && started=1
  if [[ -n "$only" ]]; then [[ "$s" == "$only" ]] && planned+=("$s"); elif (( started )); then planned+=("$s"); fi
done
plans() { [[ " ${planned[*]:-} " == *" $1 "* ]]; }

kind_clusters() { local out; out=$(kind get clusters) || return 1; sed '/^No kind clusters/d' <<<"$out"; }
verify_target() {
  local expected actual q='jsonpath={.clusters[0].cluster.server}{" "}{.clusters[0].cluster.certificate-authority-data}'
  expected=$(kind get kubeconfig --name "$cluster" 2>/dev/null | kubectl config view --raw --kubeconfig /dev/stdin --context "$CTX" --minify -o "$q" 2>/dev/null || true)
  actual=$(kubectl config view --raw --context "$CTX" --minify -o "$q" 2>/dev/null || true)
  [[ -n "$expected" && "$actual" == "$expected" ]]
}
available_gib() { free -g | awk '/^Mem:/ {print $7}'; }
# Ours: the marker ConfigMap this script writes right after kind create.
ours() {
  local owner
  owner=$("${K[@]}" -n uk8s-stack-system get configmap uk8s-stack-owner --ignore-not-found -o json) || return 1
  [[ -n "$owner" ]] || return 1
  if [[ -n "$aks_context" ]]; then
    jq -e '.data.createdBy == "scripts/stack/up.sh" and .data.profile == "aks"' <<< "$owner" >/dev/null
  else
    jq -e '.data.createdBy == "scripts/stack/up.sh" and (.data.profile // "kind") == "kind"' <<< "$owner" >/dev/null
  fi
}


aks_preflight() {
  python3 -I "$HERE/aks-preflight.py" --subscription "${STACK_AKS_SUBSCRIPTION:?set STACK_AKS_SUBSCRIPTION}" \
    --resource-group "${STACK_AKS_RESOURCE_GROUP:?set STACK_AKS_RESOURCE_GROUP}" --cluster "$cluster" \
    --context "$CTX" --revision "${STACK_AKS_ISTIO_REVISION:?set STACK_AKS_ISTIO_REVISION}" "$@"
}

step_preflight() {
  local tool clusters missing avail need=$MIN_STEP_GIB inotify
  for tool in kubectl helm jq python3 free realpath; do command -v "$tool" >/dev/null || die "missing tool: $tool"; done
  python3 -I -c 'import cryptography, yaml' 2>/dev/null || die "python3 needs the cryptography and yaml modules"
  [[ -f "$SETTINGS" ]] || die "settings file not found: $SETTINGS"
  local required=(MODEL_HOST MODEL_PORT MODEL_PATH_PREFIX MODEL_NAME)
  [[ -n "$aks_context" ]] || required+=(NODE_DNS_SERVERS)
  missing=$(python3 -I "$HELP" placeholders "$SETTINGS" "${required[@]}")
  [[ -z "$missing" ]] || die "settings still need a value: $missing"
  if plans prereqs; then [[ -n "$model_key" ]] || die "MODEL_API_KEY is not set"; fi
  if [[ -n "$aks_context" ]]; then
    local disposable=() switch
    for switch in "${STACK_KAGENT_FENCE:-1}" "${STACK_CONTROLLER_MTLS:-1}"; do
      case "$switch" in
        1|true) ;;
        0|false)
          [[ "${STACK_AKS_DISPOSABLE_BASELINE:-0}" == 1 ]] ||
            die "disabling AKS hardening requires explicit disposable baseline opt-in"
          disposable=(--require-disposable)
          ;;
        *) die "AKS hardening switches must be 1, 0, true or false" ;;
      esac
    done
    if [[ "${STACK_AKS_LOCAL_DNS:-0}" == 1 ]]; then
      python3 -I "$HELP" local-dns "${STACK_AKS_LOCAL_DNS_RESOLVERS:-}" || die "invalid AKS LocalDNS resolver settings"
    fi
    aks_preflight "${disposable[@]}" || die "AKS target validation failed"
    "${K[@]}" wait --for=condition=Established \
      crd/gateways.gateway.networking.k8s.io crd/httproutes.gateway.networking.k8s.io --timeout=10s >/dev/null ||
      die "prepare the Gateway API CRDs before installing the AKS stack"
    if ! ours; then
      plans cluster || die "AKS target has no stack owner marker; run the cluster step first"
      local ns existing
      for ns in uk8s-stack-system ate-system kagent uk8s-stack-proof uk8s-tools-k8s uk8s-stack-app; do
        existing=$("${K[@]}" get namespace "$ns" --ignore-not-found -o name) || die "cannot inspect namespace $ns"
        [[ -z "$existing" ]] || die "refusing to adopt existing namespace $ns"
      done
    fi
    if plans release; then
      stage_chart
      python3 -I "$HERE/aks-crds.py" --context "$CTX" "$work/chart/crds" ||
        die "AKS CRD preflight failed"
    fi
    return
  fi
  for tool in kind docker curl; do command -v "$tool" >/dev/null || die "missing tool: $tool"; done
  clusters=$(kind_clusters) || die "cannot list kind clusters"
  if grep -qxF -- "$cluster" <<<"$clusters"; then
    verify_target || die "context $CTX does not point at kind cluster $cluster; nothing was changed"
    ours || die "kind cluster $cluster exists and was not created by this script; nothing was changed"
  else
    plans cluster || die "kind cluster $cluster does not exist (run the cluster step)"
    need=$MIN_CREATE_GIB
    if [[ -n "$clusters" ]]; then
      inotify=$(cat /proc/sys/fs/inotify/max_user_instances 2>/dev/null || echo 0)
      (( inotify >= 512 )) || die "fs.inotify.max_user_instances is $inotify; another kind cluster runs here and a new one needs at least 512. Nothing was changed"
    fi
  fi
  avail=$(available_gib)
  [[ "$avail" =~ ^[0-9]+$ ]] || die "cannot read available memory"
  (( avail >= need )) || die "only ${avail} GiB free, need ${need} GiB. Nothing was changed"
  say "preflight ok: $CTX, ${avail} GiB free"
}

step_cluster() {
  local image digest previous servers want have n changed=0
  if [[ -n "$aks_context" ]]; then
    if ! ours; then
      printf '%s\n' '{"apiVersion":"v1","kind":"Namespace","metadata":{"name":"uk8s-stack-system"}}' \
        '{"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":"uk8s-stack-owner","namespace":"uk8s-stack-system"},"data":{"createdBy":"scripts/stack/up.sh","profile":"aks"}}' \
        | "${K[@]}" create -f - >/dev/null || die "cannot register the AKS stack"
    fi
    return
  fi
  image=$(pin kindest-node image); digest=$(pin kindest-node digest)
  if ! kind_clusters | grep -qxF -- "$cluster"; then
    previous=$(kubectl config current-context 2>/dev/null || true)
    kind create cluster --name "$cluster" --image "$image:$(pin kindest-node)@$digest" --config "$ROOT/cluster/kind-config.yaml" \
      --wait 180s || die "kind create cluster $cluster failed"
    [[ -z "$previous" ]] || kubectl config use-context "$previous" >/dev/null || die "cannot restore current-context $previous"
    verify_target || die "context $CTX does not point at kind cluster $cluster"
    printf '{"apiVersion":"v1","kind":"Namespace","metadata":{"name":"uk8s-stack-system"}}\n{"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":"uk8s-stack-owner","namespace":"uk8s-stack-system"},"data":{"createdBy":"scripts/stack/up.sh"}}\n' \
      | "${K[@]}" apply -f - >/dev/null || die "cannot write the owner marker"
  fi
  verify_target || die "context $CTX does not point at kind cluster $cluster"
  # Docker 29 kind nodes need real resolvers (docs/CLUSTER.md); same fix as cluster/rebuild.sh.
  servers=$(setting NODE_DNS_SERVERS)
  want=$(for n in $servers; do printf 'nameserver %s\n' "$n"; done; printf 'options ndots:0\n')
  for n in $(kind get nodes --name "$cluster"); do
    have=$(docker exec "$n" cat /etc/resolv.conf) || die "cannot read resolv.conf on $n"
    if [[ "$have" != "$want" ]]; then
      printf '%s\n' "$want" | docker exec -i "$n" sh -c 'cat > /etc/resolv.conf' || die "cannot write resolv.conf on $n"
      changed=1
    fi
  done
  (( changed == 0 )) || "${K[@]}" -n kube-system rollout restart deploy/coredns >/dev/null
  "${K[@]}" -n kube-system rollout status deploy/coredns --timeout=180s >/dev/null || die "CoreDNS did not become ready"
}

step_gateway_api() {
  local v; v=$(pin gateway-api)
  if [[ -z "$aks_context" ]]; then
    "${K[@]}" apply --server-side -f "https://github.com/kubernetes-sigs/gateway-api/releases/download/$v/standard-install.yaml" >/dev/null \
      || die "cannot apply Gateway API $v"
  fi
  "${K[@]}" wait --for=condition=Established crd/gateways.gateway.networking.k8s.io crd/httproutes.gateway.networking.k8s.io \
    --timeout=120s >/dev/null || die "Gateway API CRDs did not become Established"
}

revision() {
  if [[ -n "$aks_context" ]]; then printf '%s\n' "$STACK_AKS_ISTIO_REVISION"
  else pin istio | cut -d. -f1,2 | tr . -; fi
}

step_istio() {
  local v rev charts=https://blob.istio.io/istio-release/charts
  if [[ -n "$aks_context" ]]; then
    say "using managed Istio $(revision) in $istio_namespace"
    return
  fi
  v=$(pin istio); rev=$(revision)
  sed "s/<ISTIO_REVISION>/$rev/g" "$ROOT/scripts/replica/istiod-values.yaml" >"$work/istiod.yaml"
  "${H[@]}" upgrade --install istio-base base --repo "$charts" --version "$v" -n istio-system --create-namespace --wait \
    --timeout 5m >/dev/null || die "cannot install istio-base $v"
  # istiod fetches RequestAuthentication jwksUri keys itself and trusts only public roots: the API server's
  # service-account keys (the application issuer stand-in) are served with the cluster CA, so istiod gets that CA
  # through the chart's supported jwksResolverExtraRootCA (no inline keys; STACK-09, x509 unknown authority live).
  "${K[@]}" -n kube-system get configmap kube-root-ca.crt -o jsonpath='{.data.ca\.crt}' >"$work/cluster-ca.pem" \
    || die "cannot read the cluster CA"
  "${H[@]}" upgrade --install "istiod-$rev" istiod --repo "$charts" --version "$v" -n istio-system -f "$work/istiod.yaml" \
    --set-file jwksResolverExtraRootCA="$work/cluster-ca.pem" --wait --timeout 8m >/dev/null || die "cannot install istiod $v"
}

ns_json() {
  # ns_json NAME [label=value ...]
  local name=$1; shift
  python3 -I -c 'import json,sys; n,*l=sys.argv[1:]; print(json.dumps({"apiVersion":"v1","kind":"Namespace","metadata":{"name":n,"labels":dict(x.split("=",1) for x in l)}}))' "$name" "$@"
}

create_missing() {
  # create_missing NAMESPACE SECRET -- COMMAND...: create the objects COMMAND prints when SECRET is absent (never rotate).
  local ns=$1 name=$2; shift 3
  if "${K[@]}" -n "$ns" get secret "$name" >/dev/null 2>&1; then say "$ns/$name exists; kept"; return 0; fi
  "$@" | "${K[@]}" create -f - >/dev/null || die "cannot create $ns/$name"
}

step_prereqs() {
  local rev ns cert_text
  rev=$(revision)
  for ns in ate-system kagent uk8s-stack-proof uk8s-tools-k8s uk8s-stack-app; do
    case $ns in
      # uk8s.io/mesh=enabled: istiod's discovery selector (scripts/replica/istiod-values.yaml), so it publishes its root
      # CA (istio-ca-root-cert) where the stack gateway proxies join the mesh.
      kagent) ns_json "$ns" ate.dev/api-access=true uk8s.io/mesh=enabled ;;
      uk8s-tools-k8s) ns_json "$ns" "istio.io/rev=$rev" uk8s.io/mesh=enabled ;;
      ate-system|uk8s-stack-app) ns_json "$ns" uk8s.io/mesh=enabled ;;
      *) ns_json "$ns" ;;
    esac | "${K[@]}" apply -f - >/dev/null || die "cannot apply namespace $ns"
  done
  create_missing ate-system service-dns-ca-pool -- python3 -I "$HERE/prereqs.py" pools
  # The gateway certificate is re-issued (never a signer pool) when it does not carry both gateway names and the key
  # identifiers Python's strict verification requires (the readiness hooks failed CertificateUnknown without them).
  cert_text=$("${K[@]}" -n ate-system get secret uk8s-stack-gateway-tls -o jsonpath='{.data.tls\.crt}' 2>/dev/null | base64 -d \
    | openssl x509 -noout -text 2>/dev/null || true)
  if ! grep -qF "DNS:$TOOLS_HOST" <<<"$cert_text" || ! grep -qF "Authority Key Identifier" <<<"$cert_text"; then
    python3 -I "$HERE/prereqs.py" gateway-tls "$GATEWAY_HOST,$TOOLS_HOST" \
      | "${K[@]}" apply --server-side --force-conflicts --field-manager uk8s-stack -f - >/dev/null || die "cannot issue the gateway certificate"
  fi
  create_missing ate-system rustfs-credentials -- python3 -I "$HERE/prereqs.py" rustfs
  create_missing ate-system substrate-postgres-owner -- python3 -I "$HERE/prereqs.py" connections
  # The Substrate IdP serves its keys with the service-DNS CA; the gateway fetches them through a backend that trusts it.
  "${K[@]}" -n ate-system get secret service-dns-ca-pool -o json \
    | jq '{apiVersion: "v1", kind: "ConfigMap", metadata: {name: "uk8s-stack-servicedns-ca", namespace: "ate-system"},
           data: {"ca.crt": (.data["tls.crt"] | @base64d)}}' \
    | "${K[@]}" apply -f - >/dev/null || die "cannot publish the service-DNS CA"
  # The local proof serves its key set from Kubernetes. AKS readiness uses
  # Azure's public OIDC service, so the installer grants no anonymous API access.
  if [[ -z "$aks_context" ]]; then
    printf '%s\n' '{"apiVersion":"rbac.authorization.k8s.io/v1","kind":"ClusterRoleBinding","metadata":{"name":"uk8s-stack-oidc-discovery"},"roleRef":{"apiGroup":"rbac.authorization.k8s.io","kind":"ClusterRole","name":"system:service-account-issuer-discovery"},"subjects":[{"apiGroup":"rbac.authorization.k8s.io","kind":"Group","name":"system:unauthenticated"}]}' \
      | "${K[@]}" apply -f - >/dev/null || die "cannot apply the OIDC discovery binding"
  fi
  # The key goes through a pipe only (printf is a builtin): never an argument, never a file.
  printf '%s' "$model_key" \
    | jq -Rs '{apiVersion: "v1", kind: "Secret", type: "Opaque",
        metadata: {name: "uk8s-stack-model-key", namespace: "ate-system"},
        data: {Authorization: (("Bearer " + .) | @base64)}}' \
    | "${K[@]}" apply --server-side --field-manager uk8s-stack -f - >/dev/null || die "cannot apply the model key Secret"
  # ate-api-server's token authentication (upstream ate-setup CreateAPIAuthenticationConfig): the cluster's own
  # service-account issuer, verified with the projected cluster CA and token for discovery.
  "${K[@]}" get --raw /.well-known/openid-configuration | jq -er .issuer \
    | jq -Rr 'rtrimstr("\n") as $iss | {apiVersion: "v1", kind: "ConfigMap",
        metadata: {name: "ate-api-authentication", namespace: "ate-system"},
        data: {"authentication.yaml": ("jwtProviders:\n- name: kubernetes\n  issuer: " + $iss
          + "\n  audiences: [api.ate-system.svc]\n  certificateAuthorityFile: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
          + "\n  discoveryTokenFile: /var/run/secrets/kubernetes.io/serviceaccount/token\n")}}' \
    | "${K[@]}" apply --server-side --field-manager uk8s-stack -f - >/dev/null || die "cannot apply ate-api-authentication"
  "${K[@]}" apply --server-side --field-manager uk8s-stack -f "$HERE/postgres.yaml.tmpl" >/dev/null || die "cannot apply PostgreSQL"
}

stage_chart() {
  local archives=${STACK_HELM_ARCHIVES:-} name ver ref sv kv
  sv=$(pin substrate); sv=${sv#v}
  kv=$(pin kagent); kv=${kv#v}
  if [[ -z "$archives" ]]; then
    archives="$work/archives"; mkdir -p "$archives"
    while read -r name ver ref; do
      helm pull "$ref/$name" --version "$ver" -d "$archives" >/dev/null || die "cannot pull $name $ver"
    done <<EOF
agentgateway $(pin agentgateway) oci://cr.agentgateway.dev/charts
agentgateway-crds $(pin agentgateway) oci://cr.agentgateway.dev/charts
kagent $kv oci://ghcr.io/kagent-dev/kagent/helm
kagent-crds $kv oci://ghcr.io/kagent-dev/kagent/helm
substrate $sv oci://ghcr.io/kagent-dev/substrate/helm
substrate-crds $sv oci://ghcr.io/kagent-dev/substrate/helm
substrate-atelet $sv oci://ghcr.io/kagent-dev/substrate/helm
substrate-podcert $sv oci://ghcr.io/kagent-dev/substrate/helm
EOF
  fi
  python3 "$ROOT/charts/uk8s-agent-stack/prepare.py" --archives "$archives" "$work/chart" || die "cannot stage the chart"
}

stage_catalog_values() {
  # The initial chart install precedes catalog-up's GitLab deployment. On later
  # releases include its readiness hook when the configured backend exists.
  local include=()
  if [[ -n "${STACK_GITLAB_SETTINGS:-}" ]] &&
    python3 -I "$ROOT/scripts/real-tools/render.py" gitlab-ready "$STACK_GITLAB_SETTINGS"; then
    local gitlab
    gitlab=$("${K[@]}" -n uk8s-tools-gitlab get deployment uk8s-gitlab-reader-mcp \
      --ignore-not-found -o name) || die "cannot check GitLab MCP deployment"
    if [[ -n "$gitlab" ]]; then
      include=(--include gitlab-readonly)
    else
      say "GitLab readiness deferred until the catalog deploys its MCP server"
    fi
  else
    say "GitLab settings absent: catalog entry gitlab-readonly skipped (not deployed, not readiness-tested)"
  fi
  python3 -B "$ROOT/tools/catalog/render.py" helm-values "${include[@]}" >"$work/catalog-tools.json" || die "cannot render catalog values"
}

stack_values() {
  local rev issuer jwks= oidc hardening_default=1 namespaces=${STACK_MODEL_NAMESPACES:-}
  rev=$(revision)
  # A re-run of the release step without STACK_MODEL_NAMESPACES kept only the readiness agent on the model route, so every
  # catalog agent's model call was refused and their self-tests failed (chart-path suites proof, 28 Nov 2026). Unset
  # means: keep what the installed release admits.
  if [[ -z "${STACK_MODEL_NAMESPACES+set}" ]]; then
    namespaces=$("${H[@]}" get values substrate -n ate-system -o json 2>/dev/null | jq -r '.actor.modelNamespaces // empty' || true)
    [[ -z "$namespaces" ]] || say "model route namespaces kept from the installed release: $namespaces"
  fi
  if [[ -n "$aks_context" ]]; then
    oidc=$(aks_preflight --print-oidc) || die "cannot discover the managed AKS issuer and JWKS"
    issuer=$(jq -er '.issuer' <<< "$oidc")
    jwks=$(jq -er '.jwks_url' <<< "$oidc")
  else
    issuer=$("${K[@]}" get --raw /.well-known/openid-configuration | jq -er .issuer) || die "cannot read the service-account issuer"
  fi
  python3 -I "$HERE/values.py" "$work/values.json" \
    model.name="$(setting MODEL_NAME)" model.upstreamHost="$(setting MODEL_HOST)" model.upstreamPort="$(setting MODEL_PORT)" \
    model.upstreamPathPrefix="$(setting MODEL_PATH_PREFIX)" model.gatewayHost="$GATEWAY_HOST" \
    istio.revision="$rev" istio.namespace="$istio_namespace" probe.issuer="$issuer" probe.jwksUrl="$jwks" readiness.image="$PYTHON_IMAGE" \
    actor.jwksPath="${STACK_ACTOR_JWKS_PATH:-/openid/v1/jwks}" \
    actor.modelNamespaces="$namespaces" hardening.kagentFence="${STACK_KAGENT_FENCE:-$hardening_default}" \
    hardening.controllerMtls="${STACK_CONTROLLER_MTLS:-$hardening_default}" || die "cannot write stack values"
}

step_release() {
  local i d ns
  [[ -n "$aks_context" ]] || stage_chart
  stage_catalog_values
  stack_values
  if [[ -n "$aks_context" ]]; then
    python3 -I "$HERE/aks-crds.py" --context "$CTX" --create-missing "$work/chart/crds" ||
      die "cannot prepare the staged AKS CRDs"
  else
    "${K[@]}" apply --server-side --force-conflicts -f "$work/chart/crds/" >/dev/null || die "cannot apply the staged CRDs"
  fi
  "${K[@]}" wait --for=condition=Established crd/agents.api.kagent.dev crd/agentgatewayparameters.agentgateway.dev \
    crd/workerpools.ate.dev --timeout=3m >/dev/null || die "staged CRDs did not become Established"
  # No --wait: PostgreSQL's serving certificate comes from the release's own signer, and its identities are created
  # once it answers. The control plane retries its database until then.
  "${H[@]}" upgrade --install substrate "$work/chart" -n ate-system --skip-crds -f "$work/values.json" \
    -f "$work/catalog-tools.json" --timeout 10m >/dev/null || die "helm upgrade --install substrate failed"
  "${K[@]}" -n ate-system rollout status statefulset/postgres --timeout="$ROLLOUT_TIMEOUT" >/dev/null || die "PostgreSQL did not become ready"
  for i in $(seq 1 30); do
    "${K[@]}" -n ate-system exec -i postgres-0 -c postgres -- psql --no-psqlrc -v ON_ERROR_STOP=1 -U postgres -d atepg -q \
      <"$HERE/postgres-setup.sql" >/dev/null 2>&1 && break
    (( i < 30 )) || die "cannot create the database identities"
    sleep 4
  done
  say "database identities ready"
  for ns in ate-system kagent; do
    for d in $("${K[@]}" -n "$ns" get deploy -o name); do
      "${K[@]}" -n "$ns" rollout status "$d" --timeout="$ROLLOUT_TIMEOUT" >/dev/null || die "$ns $d did not become ready"
    done
  done
  "${K[@]}" -n ate-system rollout status daemonset/atelet --timeout="$ROLLOUT_TIMEOUT" >/dev/null || die "atelet did not become ready"
  "${K[@]}" -n ate-system wait --for=condition=Programmed gateway/uk8s-stack-gateway --timeout=5m >/dev/null \
    || die "gateway uk8s-stack-gateway was not Programmed"
  "${H[@]}" status substrate -n ate-system -o json | jq -e '.info.status == "deployed"' >/dev/null || die "release substrate is not deployed"
  say "release substrate deployed"
}

step_tools() {
  local rev api account local_dns=false resolvers=''
  rev=$(revision)
  account=$("${K[@]}" -n ate-system get deploy uk8s-stack-gateway -o jsonpath='{.spec.template.spec.serviceAccountName}') \
    || die "cannot read the stack gateway service account"
  printf 'GATEWAY_NAMESPACE=ate-system\nGATEWAY_SERVICE_ACCOUNT=%s\nGATEWAY_POD_LABEL=uk8s-stack-gateway\nTRUST_DOMAIN=cluster.local\nASM_REVISION=%s\nISTIO_NAMESPACE=%s\n' \
    "$account" "$rev" "$istio_namespace" >"$work/stack-gateway.env"
  printf 'GATEWAY_NAMESPACE=uk8s-stack-app\nGATEWAY_SERVICE_ACCOUNT=uk8s-stack-app\nGATEWAY_POD_LABEL=uk8s-stack-app\nTRUST_DOMAIN=cluster.local\nASM_REVISION=%s\nISTIO_NAMESPACE=%s\n' \
    "$rev" "$istio_namespace" >"$work/app-gateway.env"
  api=$("${K[@]}" -n default get endpointslices -l kubernetes.io/service-name=kubernetes -o json |
    jq -er '[.items[].endpoints[].addresses[] | . + (if contains(":") then "/128" else "/32" end)] | unique | join(",")') \
    || die "cannot read the API server endpoints"
  if [[ -n "$aks_context" && "${STACK_AKS_LOCAL_DNS:-0}" == 1 ]]; then
    "${K[@]}" get crd ciliumnetworkpolicies.cilium.io >/dev/null || die "AKS LocalDNS profile requires Cilium policies"
    local_dns=true
    resolvers=$STACK_AKS_LOCAL_DNS_RESOLVERS
  elif [[ -n "$aks_context" ]]; then
    python3 -I "$HERE/local-dns-cleanup.py" --context "$CTX" --cluster "$cluster" --scope k8s-mcp ||
      die "cannot retire the Kubernetes MCP LocalDNS policy"
  fi
  printf 'AKS_LOCAL_DNS=%s\nAKS_LOCAL_DNS_RESOLVERS=%s\n' "$local_dns" "$resolvers" >>"$work/stack-gateway.env"
  python3 -I "$ROOT/scripts/real-tools/render.py" k8s-stack "$work/stack-gateway.env" "$work/app-gateway.env" uk8s-stack-proof "$api" \
    >"$work/tools.json" || die "cannot render the catalog tool server"
  "${K[@]}" apply --server-side --field-manager uk8s-stack -f "$work/tools.json" >/dev/null || die "cannot apply the catalog tool server"
  "${K[@]}" -n uk8s-tools-k8s rollout status deployment/uk8s-k8s-reader-mcp --timeout="$ROLLOUT_TIMEOUT" >/dev/null || die "tool server not ready"
}

step_test() {
  # A short-lived readiness token from the API server (no private key anywhere): the gateway verifies it with the
  # API server's own keys over the cluster CA. It goes through a pipe only.
  "${K[@]}" -n ate-system get secret uk8s-stack-gateway-ca -o jsonpath='{.data.ca\.crt}' | base64 -d >"$work/gateway-ca.crt" \
    || die "cannot read the gateway CA"
  "${K[@]}" -n kagent create token uk8s-stack-readiness --audience uk8s-stack-readiness --duration 1h \
    | jq -Rs --rawfile ca "$work/gateway-ca.crt" --arg key app-token \
      '{apiVersion: "v1", kind: "Secret", type: "Opaque", metadata: {name: "uk8s-stack-readiness", namespace: "kagent"},
        data: {($key): (rtrimstr("\n") | @base64), "ca.crt": ($ca | @base64)}}' \
    | "${K[@]}" apply --server-side --field-manager uk8s-stack -f - >/dev/null || die "cannot write the readiness credentials"
  "${K[@]}" -n kagent wait --for=condition=Ready agents.api.kagent.dev/uk8s-stack-test-agent --timeout=5m >/dev/null \
    || die "the readiness test agent did not become Ready"
  # No --logs: helm looks for pods named after the hooks, and Job pods are not (it failed a passing run). Each hook's
  # own pass/fail lines are printed from its Job instead; they never contain a token or response content.
  local status=0 mode
  "${H[@]}" test substrate -n ate-system --timeout 15m || status=$?
  for mode in model tools agent; do
    say "hook $mode:"; "${K[@]}" -n kagent logs "job/uk8s-stack-test-$mode" --tail=20 2>/dev/null || true
  done
  (( status == 0 )) || die "helm test failed"
  say "helm test passed: model, tools and agent readiness hooks"
}

say "step preflight"
step_preflight
for s in "${planned[@]}"; do
  avail=$(available_gib)
  (( avail >= MIN_STEP_GIB )) || die "only ${avail} GiB free before step $s; need ${MIN_STEP_GIB} GiB"
  say "step $s"
  "step_${s//-/_}"
done
say "done: ${planned[*]:-} on $CTX"
