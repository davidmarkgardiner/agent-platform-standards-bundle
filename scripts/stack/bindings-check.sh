#!/usr/bin/env bash
# scripts/stack/bindings-check.sh: read-only check of the catalog Kubernetes tool's data permissions (STACK-13) on a
# stack built by scripts/stack/up.sh and catalog-up.sh. For every SecureAgent: the tool server's identity may read pods
# and events in the agent's namespace exactly when the agent is granted a catalog entry served by that server, and may
# never read Secrets, write, exec or act cluster-wide. Also checks former agent namespaces. Uses read-only
# inventory queries and SubjectAccessReviews (kubectl auth can-i --as).
# Usage: scripts/stack/bindings-check.sh --cluster NAME      Exit 0 every check PASS, 1 any FAIL, 2 usage.
set -euo pipefail
cluster=''
while (($#)); do
  case $1 in
    --cluster) cluster=${2-}; shift 2 || exit 2 ;;
    *) echo "usage: bindings-check.sh --cluster NAME" >&2; exit 2 ;;
  esac
done
[[ "$cluster" =~ ^[a-z0-9]([a-z0-9-]{0,30}[a-z0-9])?$ && "$cluster" != kagent-lab ]] || { echo "bindings-check: --cluster NAME" >&2; exit 2; }
ROOT=$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
context=${STACK_AKS_CONTEXT:-kind-$cluster}
if [[ -n "${STACK_AKS_CONTEXT:-}" ]]; then
  [[ "$context" != kind-* ]] || { echo "bindings-check: expected a verified AKS context" >&2; exit 2; }
  python3 -I "$ROOT/scripts/stack/aks-preflight.py" --context "$context" --cluster "$cluster" \
    --subscription "${STACK_AKS_SUBSCRIPTION:?set STACK_AKS_SUBSCRIPTION}" \
    --resource-group "${STACK_AKS_RESOURCE_GROUP:?set STACK_AKS_RESOURCE_GROUP}" \
    --revision "${STACK_AKS_ISTIO_REVISION:?set STACK_AKS_ISTIO_REVISION}" --require-owner
fi
K=(kubectl --context "$context" --request-timeout=10s)
SA=system:serviceaccount:uk8s-tools-k8s:uk8s-k8s-reader
# A real service-account token includes these groups. Check inherited grants too.
identity=(--as "$SA" --as-group system:authenticated --as-group system:serviceaccounts
          --as-group system:serviceaccounts:uk8s-tools-k8s)
entries=$(jq -c '[to_entries[] | select(.value.server == "uk8s-k8s-reader-mcp") | .key]' "$ROOT/catalog/tools.json")
if ! agents=$("${K[@]}" get secureagents.kro.run -o json |
  jq -er --arg aks "${STACK_AKS_CONTEXT:-}" --argjson e "$entries" '
    if (.items | type) != "array" or (.items | length) == 0 then
      error("expected a nonempty SecureAgent inventory")
    else
      .items[] | [ .metadata.name,
        (($aks == "" or .metadata.name != "uk8s-lookout-review") and any(.spec.tools[]?; .entry as $x | $e | any(. == $x))),
        ((.spec.tools // []) | length > 0)
      ] | @tsv
    end'); then
  echo "bindings-check: FAIL cannot read a nonempty SecureAgent inventory"
  exit 1
fi
expected=$(jq -r .metadata.name "$ROOT"/catalog/examples/*.json | sort -u)
missing=$(comm -23 <(printf '%s\n' "$expected") <(cut -f1 <<<"$agents" | sort -u))
[[ -z "$missing" ]] || { echo "bindings-check: FAIL expected agents missing: $(paste -sd, - <<<"$missing")"; exit 1; }
if ! catalog_namespaces=$("${K[@]}" get namespaces -l uk8s.io/secure-agent=true -o json |
  jq -r 'if (.items | type) != "array" then error("expected a namespace list")
         else .items[].metadata.name end'); then
  echo "bindings-check: could not verify catalog namespaces" >&2
  exit 1
fi
fails=0
check() { # check WANT LABEL VERB RESOURCE [SCOPE...]
  local want=$1 label=$2 got status=0 expected=0; shift 2
  [[ "$want" == yes ]] || expected=1
  got=$("${K[@]}" auth can-i "$@" "${identity[@]}") || status=$?
  # AKS adds the Azure authorizer's reason to an otherwise definitive denial.
  if [[ "$got" == "no - "* && "$got" != *$'\n'* ]]; then got=no; fi
  if [[ "$got" == "$want" ]] && (( status == expected )); then
    echo "PASS $label: $got"
  else
    echo "FAIL $label: $got (exit $status; want $want, exit $expected)"
    fails=$((fails + 1))
  fi
}
# Include surviving reader bindings even if the agent namespace label was removed.
binding_namespaces=$("${K[@]}" get rolebindings -A -o json |
  jq -r 'if (.items | type) != "array" then error("expected a RoleBinding list")
         else .items[] | select(
           (.roleRef.kind == "ClusterRole" and .roleRef.name == "uk8s-k8s-reader") or
           (.roleRef.kind == "Role" and .roleRef.name == "uk8s-self-test-challenge-reader")) | .metadata.namespace end') ||
  { echo "bindings-check: could not verify reader bindings" >&2; exit 1; }
# Probe the independent release contract even if the role renderer omits a grant.
rules=$(jq -ce '[.[] | .apiGroups[] as $group | .resources[] as $resource | .verbs[] as $verb |
           ($resource | split("/")) as $parts |
           {group:$group, resource:$parts[0], subresource:($parts[1] // ""), verb:$verb}] | .[]' \
  "$ROOT/catalog/kubernetes-reader-permissions.json") ||
  { echo "bindings-check: could not load reader permissions" >&2; exit 1; }

check_reader() {
  local namespace=$1 granted=$2 challenge=$3 row want query result allowed label
  while IFS= read -r row; do
    query=$(jq -c --arg namespace "$namespace" '{
      apiVersion:"authorization.k8s.io/v1", kind:"SelfSubjectAccessReview",
      spec:{resourceAttributes:(. + {namespace:$namespace})}}' <<<"$row")
    want=$granted
    if [[ "$challenge" == true ]] &&
      jq -e '.group == "" and .resource == "configmaps" and .verb == "list"' <<<"$row" >/dev/null; then
      want=true
    fi
    label=$(jq -r '[.verb, (.resource + (if .subresource == "" then "" else "/" + .subresource end)
      + (if .group == "" then "" else "." + .group end))] | join(" ")' <<<"$row")
    if result=$("${K[@]}" create --raw /apis/authorization.k8s.io/v1/selfsubjectaccessreviews -f - "${identity[@]}" <<<"$query") &&
      allowed=$(jq -r '.status | select((.evaluationError // "") == "") | .allowed | booleans' <<<"$result") &&
      [[ "$allowed" == "$want" ]]; then
      echo "PASS $namespace $label: $allowed"
    else
      echo "FAIL $namespace $label (expected allowed=$want)"
      fails=$((fails + 1))
    fi
  done <<<"$rules"
  check no "$namespace list secrets" list secrets -n "$namespace"
  check no "$namespace get secrets" get secrets -n "$namespace"
  check no "$namespace create pods" create pods -n "$namespace"
  check no "$namespace delete pods" delete pods -n "$namespace"
  check no "$namespace create pods/exec" create pods --subresource=exec -n "$namespace"
}

declare -A active_agents=([uk8s-stack-proof]=1)
while IFS=$'\t' read -r agent granted challenge; do
  [[ -n "$agent" ]] || continue
  active_agents["$agent"]=1
  check_reader "$agent" "$granted" "$challenge"
done <<<"$agents"
while IFS= read -r namespace; do
  [[ -n "$namespace" && -z "${active_agents[$namespace]:-}" ]] || continue
  check_reader "$namespace" false false
done < <(printf '%s\n' "$catalog_namespaces" "$binding_namespaces" | sort -u)
check no "cluster-wide list pods" list pods --all-namespaces
check no "cluster-wide list secrets" list secrets --all-namespaces
check no "kube-system list pods" list pods -n kube-system
echo "bindings-check: $fails failed"
(( fails == 0 ))
