"""Offline regression checks for catalog binding and GitLab policy reconciliation."""
import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_real_tools import GITLAB

ROOT = Path(__file__).resolve().parents[1]


class CatalogBindingCleanupTest(unittest.TestCase):
    def test_cleanup_targets_only_the_removed_catalog_binding(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            expected_role = {"apiGroup": "rbac.authorization.k8s.io", "kind": "ClusterRole", "name": "uk8s-k8s-reader"}
            expected_subject = {"kind": "ServiceAccount", "name": "uk8s-k8s-reader", "namespace": "uk8s-tools-k8s"}
            bindings = []
            for namespace, name, role, subjects in (
                ("uk8s-stale", "uk8s-k8s-reader", expected_role, [expected_subject]),
                ("uk8s-stack-proof", "uk8s-k8s-reader", expected_role, [expected_subject]),
                ("uk8s-other", "other-binding", expected_role, [expected_subject]),
                ("uk8s-other-role", "uk8s-k8s-reader", {}, [expected_subject]),
                ("uk8s-other-subject", "uk8s-k8s-reader", expected_role, []),
                ("default", "uk8s-k8s-reader", expected_role, [expected_subject]),
            ):
                bindings.append({"metadata": {"name": name, "namespace": namespace, "uid": namespace + "-uid", "resourceVersion": "42",
                                              "labels": {"uk8s.io/catalog-managed": "true"}},
                                 "roleRef": role, "subjects": subjects})
            (root / "bindings.json").write_text(json.dumps({"items": bindings}))
            policy_name = "uk8s-gitlab-reader-mcp-backend-auth"
            policy_spec = {
                "targetRefs": [{"group": "agentgateway.dev", "kind": "AgentgatewayBackend",
                                "name": "uk8s-gitlab-reader-mcp"}],
                "backend": {"auth": {"secretRef": {"name": policy_name}}},
            }
            namespaces = []
            for ns in ("uk8s-stale", "uk8s-lookout-review", "uk8s-legacy", "uk8s-wrong-backend", "uk8s-wrong-secret"):
                namespaces.append({"metadata": {"name": ns,
                                                 "labels": {"app.kubernetes.io/part-of": ns},
                                                 "annotations": {"uk8s.io/pod-security-exception": "substrate-worker"}}})
            (root / "namespaces.json").write_text(json.dumps({"items": namespaces}))
            policies = []
            for ns in ("uk8s-lookout-review", "uk8s-legacy", "uk8s-wrong-backend", "uk8s-wrong-secret", "uk8s-foreign"):
                policy = {"apiVersion": "agentgateway.dev/v1alpha1", "kind": "AgentgatewayPolicy",
                          "metadata": {"name": policy_name, "namespace": ns, "uid": "policy-uid",
                                       "resourceVersion": "54", "labels": {"uk8s.io/gitlab-policy-owner": "catalog-gitlab"}},
                          "spec": json.loads(json.dumps(policy_spec))}
                if ns == "uk8s-legacy":
                    policy["metadata"]["labels"] = {"app.kubernetes.io/part-of": "uk8s-real-tools",
                                                     "uk8s.io/real-tool": "uk8s-gitlab-reader-mcp"}
                elif ns == "uk8s-wrong-backend":
                    policy["spec"]["targetRefs"][0]["name"] = "uk8s-other"
                elif ns == "uk8s-wrong-secret":
                    policy["spec"]["backend"]["auth"]["secretRef"]["name"] = "uk8s-other"
                policies.append(policy)
            (root / "policies.json").write_text(json.dumps({"items": policies}))
            kubectl = root / "kubectl"
            kubectl.write_text("""#!/usr/bin/env bash
case "$*" in
  *'get configmap uk8s-stack-owner'*) printf '{"data":{"createdBy":"scripts/stack/up.sh","profile":"%s"}}' "${FIXTURE_PROFILE:-kind}" ;;
  *'get secureagents.kro.run'*)
    entry=${FIXTURE_AGENT_TOOL:-}
    printf '{"items":[{"metadata":{"name":"uk8s-lookout-review"},"spec":{"tools":[{"entry":"%s"}]}}]}' "$entry" ;;
  *'get rolebindings'*)
    [[ "$*" == *uk8s.io/catalog-managed=true* ]] || exit 3
    cat "$FIXTURE/bindings.json" ;;
  *'get namespaces'*) cat "$FIXTURE/namespaces.json" ;;
  *'delete --raw'*) printf '%s\n' "$5" >> "$FIXTURE/deleted"
    case "$5" in
      */rolebindings/*) cat >"$FIXTURE/delete-options.json" ;;
      */agentgatewaypolicies/*) cp "$7" "$FIXTURE/policy-delete-options.json" ;;
      */secrets/*) cp "$7" "$FIXTURE/secret-delete-options.json" ;;
    esac ;;
  *'get deployment uk8s-gitlab-reader-mcp'*)
    if [[ "${FIXTURE_DEPLOYED:-0}" == 1 ]]; then echo deployment/uk8s-gitlab-reader-mcp; fi ;;
  *'get secret uk8s-gitlab-reader-mcp-bearer'*) printf '%s' "$FIXTURE_BEARER" ;;
  *'create secret generic'*) cat >/dev/null; echo '{"kind":"Secret","metadata":{"name":"test-secret"}}' ;;
  *'create -f -'*|*'replace -f -'*)
    write=$(cat)
    if [[ $(jq -r .kind <<< "$write") == AgentgatewayPolicy ]]; then
      printf '%s\n' "$3" > "$FIXTURE/policy-write-action"
      printf '%s\n' "$write" > "$FIXTURE/policy-write.json"
    fi ;;
  *'get secrets -A'*) printf '%s\n' "uk8s-orphan|secret-uid|31|${FIXTURE_OWNER:-catalog-gitlab}"
    if [[ "${FIXTURE_OWNER:-}" == external ]]; then echo 'uk8s-second-orphan|another-uid|44|catalog-gitlab'; fi ;;
  *'get agentgatewaypolicies.agentgateway.dev'*)
    [[ "${FIXTURE_POLICY_OFFLINE:-0}" != 1 ]] || exit 5
    cat "$FIXTURE/policies.json" ;;
  *) exit 4 ;;
esac
""")
            kubectl.chmod(0o700)
            free = root / "free"
            free.write_text("#!/usr/bin/env bash\necho 'Mem: 32 8 0 0 0 20'\n")
            free.chmod(0o700)
            env = dict(os.environ, PATH=f"{root}:{os.environ['PATH']}", FIXTURE=scratch, XDG_STATE_HOME=scratch)
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/stack/catalog-up.sh"), "--cluster", "fixture", "--only", "bindings"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root / "deleted").read_text().splitlines(),
                             [
                                 "/apis/rbac.authorization.k8s.io/v1/namespaces/uk8s-stale/rolebindings/uk8s-k8s-reader",
                                 "/api/v1/namespaces/uk8s-orphan/secrets/uk8s-gitlab-reader-mcp-backend-auth",
                                 "/apis/agentgateway.dev/v1alpha1/namespaces/uk8s-lookout-review/agentgatewaypolicies/uk8s-gitlab-reader-mcp-backend-auth",
                             ])
            for ns in ("uk8s-legacy", "uk8s-wrong-backend", "uk8s-wrong-secret", "uk8s-foreign"):
                self.assertIn(f"leaving GitLab backend policy in {ns}", result.stderr)
            policy_delete = json.loads((root / "policy-delete-options.json").read_text())
            self.assertEqual(policy_delete["preconditions"], {"uid": "policy-uid", "resourceVersion": "54"})
            body = json.loads((root / "delete-options.json").read_text())
            self.assertEqual(body["preconditions"], {"uid": "uk8s-stale-uid", "resourceVersion": "42"})
            refused = subprocess.run(
                ["bash", str(ROOT / "scripts/stack/catalog-up.sh"), "--cluster", "fixture", "--only", "bindings"],
                env=dict(env, FIXTURE_PROFILE="aks"), capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("has no kind stack owner marker", refused.stderr)
            secret_delete = json.loads((root / "secret-delete-options.json").read_text())
            self.assertEqual(secret_delete["preconditions"], {"uid": "secret-uid", "resourceVersion": "31"})
            before = (root / "deleted").read_text().splitlines().count(
                "/api/v1/namespaces/uk8s-orphan/secrets/uk8s-gitlab-reader-mcp-backend-auth")
            unowned = subprocess.run(
                ["bash", str(ROOT / "scripts/stack/catalog-up.sh"), "--cluster", "fixture", "--only", "bindings"],
                env=dict(env, FIXTURE_OWNER="external"), capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(unowned.returncode, 0)
            self.assertIn("unowned GitLab credential", unowned.stderr)
            self.assertEqual((root / "deleted").read_text().splitlines().count(
                "/api/v1/namespaces/uk8s-orphan/secrets/uk8s-gitlab-reader-mcp-backend-auth"), before)
            self.assertIn(
                "/api/v1/namespaces/uk8s-second-orphan/secrets/uk8s-gitlab-reader-mcp-backend-auth",
                (root / "deleted").read_text(),
            )
            deployed = subprocess.run(
                ["bash", str(ROOT / "scripts/stack/catalog-up.sh"), "--cluster", "fixture", "--only", "bindings"],
                env=dict(env, FIXTURE_DEPLOYED="1", STACK_GITLAB_SETTINGS=""),
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(deployed.returncode, 0, deployed.stderr)
            self.assertEqual((root / "deleted").read_text().count(
                "/api/v1/namespaces/uk8s-orphan/secrets/uk8s-gitlab-reader-mcp-backend-auth"), before + 1)
            before = (root / "deleted").read_text().count(
                "/api/v1/namespaces/uk8s-orphan/secrets/uk8s-gitlab-reader-mcp-backend-auth")
            degraded = subprocess.run(
                ["bash", str(ROOT / "scripts/stack/catalog-up.sh"), "--cluster", "fixture", "--only", "bindings"],
                env=dict(env, FIXTURE_POLICY_OFFLINE="1"), capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(degraded.returncode, 0)
            self.assertIn("cannot read existing GitLab MCP policies", degraded.stderr)
            self.assertEqual((root / "deleted").read_text().count(
                "/api/v1/namespaces/uk8s-orphan/secrets/uk8s-gitlab-reader-mcp-backend-auth"), before + 1)
            missing_settings = subprocess.run(
                ["bash", str(ROOT / "scripts/stack/catalog-up.sh"), "--cluster", "fixture", "--only", "bindings"],
                env=dict(env, FIXTURE_DEPLOYED="1", FIXTURE_AGENT_TOOL="gitlab-readonly", STACK_GITLAB_SETTINGS=""),
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(missing_settings.returncode, 0)
            self.assertIn("supply valid STACK_GITLAB_SETTINGS", missing_settings.stderr)
            self.assertEqual((root / "deleted").read_text().count(
                "/api/v1/namespaces/uk8s-orphan/secrets/uk8s-gitlab-reader-mcp-backend-auth"), before + 2)

            legacy_policy = policies[1]
            legacy_policy["metadata"]["namespace"] = "uk8s-lookout-review"
            (root / "policies.json").write_text(json.dumps({"items": [legacy_policy]}))
            active_legacy = subprocess.run(
                ["bash", str(ROOT / "scripts/stack/catalog-up.sh"), "--cluster", "fixture", "--only", "bindings"],
                env=dict(env, FIXTURE_DEPLOYED="1", FIXTURE_AGENT_TOOL="gitlab-readonly"),
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(active_legacy.returncode, 0)
            self.assertIn("verify ownership and migrate it explicitly", active_legacy.stderr)
            self.assertIn("GitLab policy conflicts prevented provisioning", active_legacy.stderr)

            gitlab_settings = root / "gitlab.env"
            gitlab_settings.write_text(GITLAB)
            active_env = dict(env, FIXTURE_DEPLOYED="1", FIXTURE_AGENT_TOOL="gitlab-readonly",
                              STACK_GITLAB_SETTINGS=str(gitlab_settings),
                              FIXTURE_BEARER=base64.b64encode(b"0" * 64).decode())
            for existing, expected_action in (([], "create"), ([policies[0]], "replace")):
                (root / "policies.json").write_text(json.dumps({"items": existing}))
                active = subprocess.run(
                    ["bash", str(ROOT / "scripts/stack/catalog-up.sh"), "--cluster", "fixture", "--only", "bindings"],
                    env=active_env, capture_output=True, text=True, check=False,
                )
                self.assertEqual(active.returncode, 0, active.stderr)
                self.assertEqual((root / "policy-write-action").read_text().strip(), expected_action)
                written = json.loads((root / "policy-write.json").read_text())
                if existing:
                    self.assertEqual(written, existing[0])
                else:
                    self.assertEqual(written["spec"], policy_spec)
                    self.assertEqual(written["metadata"]["labels"]["uk8s.io/gitlab-policy-owner"], "catalog-gitlab")
