#!/usr/bin/env bash
# Adds the uk8s admission policies (policies/admission/uk8s-admission.yaml): ValidatingAdmissionPolicy and bindings,
# built in to Kubernetes, no new component. Additive and idempotent: it creates only cluster-scoped objects labelled
# app.kubernetes.io/part-of=uk8s-admission, whose bindings exclude every namespace that existed before this project.
# On kind, --mode audit starts with Warn and Audit (nothing refused). Managed installs require --mode deny.
# The image-digest policy
# is always Warn and Audit (evidence/hardening2.md). Rules: SEC-010, SEC-013, KRO-004, MSH-001.
# Settings: WORKER_IMAGE, TRUST_DOMAIN, GATEWAY_NAMESPACE and GATEWAY_SERVICE_ACCOUNT from $KRO_SETTINGS (default
# ~/.config/agent-platform-standards/kro-settings.env), the same file scripts/kro/install.sh reads.
# Usage: ADMISSION_CONTEXT=<KIND_CONTEXT> bash scripts/admission/up.sh [--mode audit|deny] [--render] [--check]
#   --render prints the filled manifests and contacts no cluster.
#   --check then runs scripts/admission/check.py: a server-side dry run of every fixture (nothing is created).
# Exit codes: 0 applied (or rendered), 1 a command failed, 2 bad usage or missing settings.
set -euo pipefail
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
source "$here/lib.sh"

mode=deny render_only=0 run_check=0
while (( $# )); do
  case "$1" in
    --mode) mode=${2:-}; shift 2 || usage ;;
    --render) render_only=1; shift ;;
    --check) run_check=1; shift ;;
    *) usage ;;
  esac
done
[[ "$mode" == audit || "$mode" == deny ]] || usage

load_settings
if (( render_only )); then
  [[ -z "$(setting PROXY_IMAGE_REFS)" ]] ||
    die "managed proxy image references require verified AKS admission installation"
  render_policies "$mode"
  exit 0
fi
preflight install "$mode"
memory_guard
"${K[@]}" api-resources --api-group=admissionregistration.k8s.io -o name | grep -qx validatingadmissionpolicies.admissionregistration.k8s.io \
  || die "this cluster does not serve ValidatingAdmissionPolicy (needs Kubernetes 1.30 or later)"
"${K[@]}" get crd peerauthentications.security.istio.io >/dev/null 2>&1 || say "Istio CRDs are missing: the mesh policies will match nothing yet"
say "applying the uk8s admission policies in $mode mode to $ADMISSION_CONTEXT"
applied=$(render_policies "$mode" | "${K[@]}" apply -f - -o name)
expected=$(printf '%s\n' "$applied" | sed -n 's|^validatingadmissionpolicy.admissionregistration.k8s.io/||p')
[[ -n "$expected" ]] || die "apply returned no admission policies"
# The API server type-checks each policy's CEL; a warning here means an expression did not compile against the schema.
for _ in $(seq 1 30); do
  policies=$("${K[@]}" get validatingadmissionpolicies -l "$OWNER_LABEL" -o json)
  pending=$(jq --arg expected "$expected" '
    [.items[] | select(.status.observedGeneration == .metadata.generation)
      | .metadata.name] as $current
    | ((($expected | split("\n")) - $current) | length)
      + ([.items[] | select(.status.observedGeneration != .metadata.generation)] | length)
  ' <<< "$policies")
  [[ "$pending" == 0 ]] && break
  sleep 2
done
[[ "$pending" == 0 ]] || die "expected admission policies are missing or type-checking did not finish"
warnings=$(jq -r '.items[]
  | select((.status.typeChecking.expressionWarnings // [] | length) > 0)
  | "\(.metadata.name): \(.status.typeChecking.expressionWarnings)"' <<< "$policies")
[[ -z "$warnings" ]] || die "type-check warnings: $warnings"
if (( run_check )); then python3 -I "$here/check.py" --context "$ADMISSION_CONTEXT" --mode "$mode" || die "admission fixtures not as expected"; fi
say "applied: $("${K[@]}" get validatingadmissionpolicybindings -l "$OWNER_LABEL" -o jsonpath='{range .items[*]}{.metadata.name}={.spec.validationActions} {end}')"
