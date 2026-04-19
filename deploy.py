#!/usr/bin/env python3
"""
=============================================================
  Multi-Tier K8s Deployment Orchestrator
  Deploys: MySQL → Auth → API → Frontend → Gateway → RBAC
=============================================================

Usage:
  python3 deploy.py --action deploy    # Deploy everything
  python3 deploy.py --action teardown  # Delete everything
  python3 deploy.py --action status    # Check pod/service status
"""

import subprocess
import sys
import time
import argparse
import logging

# ─────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# MANIFEST ORDER (dependency order matters)
# ─────────────────────────────────────────────
MANIFESTS = [
    ("RBAC & Network Policies",  "manifests/rbac/rbac.yaml"),
    ("MySQL (Data Layer)",        "manifests/mysql/mysql.yaml"),
    ("Auth Service",              "manifests/auth/auth.yaml"),
    ("API Service",               "manifests/api/api.yaml"),
    ("Frontend",                  "manifests/frontend/frontend.yaml"),
    ("Gateway + TLS",             "manifests/gateway/gateway.yaml"),
]

NAMESPACE = "webapp"


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def run(cmd: str, check: bool = True) -> tuple[int, str, str]:
    """Run a shell command, return (returncode, stdout, stderr)."""
    result = subprocess.run(
        cmd, shell=True, capture_output=True, text=True
    )
    if check and result.returncode != 0:
        logger.error(f"Command failed: {cmd}\n{result.stderr}")
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def kubectl_apply(manifest_path: str) -> bool:
    """Apply a YAML manifest with kubectl."""
    code, out, err = run(f"kubectl apply -f {manifest_path}")
    if code == 0:
        logger.info(f"  ✅ Applied: {manifest_path}")
        return True
    logger.error(f"  ❌ Failed:  {manifest_path}\n     {err}")
    return False


def kubectl_delete(manifest_path: str) -> bool:
    """Delete resources defined in a YAML manifest."""
    code, _, err = run(f"kubectl delete -f {manifest_path} --ignore-not-found=true")
    if code == 0:
        logger.info(f"  🗑️  Deleted: {manifest_path}")
        return True
    logger.error(f"  ❌ Failed to delete: {manifest_path}\n     {err}")
    return False


def wait_for_deployment(name: str, timeout: int = 120) -> bool:
    """Wait until a Deployment's pods are Ready."""
    logger.info(f"  ⏳ Waiting for deployment/{name} to be ready...")
    code, _, _ = run(
        f"kubectl rollout status deployment/{name} -n {NAMESPACE} --timeout={timeout}s"
    )
    if code == 0:
        logger.info(f"  ✅ {name} is ready.")
        return True
    logger.warning(f"  ⚠️  {name} did not become ready within {timeout}s.")
    return False


def wait_for_mysql(timeout: int = 180) -> bool:
    """Wait for MySQL StatefulSet pod to be Running and ready."""
    logger.info("  ⏳ Waiting for MySQL to be ready (this may take ~30s)...")
    deadline = time.time() + timeout
    while time.time() < deadline:
        code, out, _ = run(
            f"kubectl get pod -n {NAMESPACE} -l app=mysql "
            f"-o jsonpath='{{.items[0].status.containerStatuses[0].ready}}'",
            check=False
        )
        if out.strip() == "true":
            logger.info("  ✅ MySQL is ready.")
            return True
        time.sleep(5)
    logger.error("  ❌ MySQL did not become ready in time.")
    return False


# ─────────────────────────────────────────────
# ACTIONS
# ─────────────────────────────────────────────

def deploy():
    """Deploy all manifests in dependency order."""
    print("\n" + "=" * 55)
    print("  DEPLOYING MULTI-TIER WEBAPP TO KUBERNETES")
    print("=" * 55 + "\n")

    failed = []
    for label, path in MANIFESTS:
        print(f"[→] {label}")
        if not kubectl_apply(path):
            failed.append(label)
            continue

        # Wait for stateful/deployment resources to be ready
        if "mysql" in path.lower():
            wait_for_mysql()
        elif "auth" in path.lower():
            wait_for_deployment("auth-service")
        elif "api" in path.lower():
            wait_for_deployment("api-service")
        elif "frontend" in path.lower():
            wait_for_deployment("frontend")

    print("\n" + "=" * 55)
    if failed:
        print(f"  ⚠️  Deployment finished with {len(failed)} error(s):")
        for f in failed:
            print(f"     - {f}")
    else:
        print("  ✅ All resources deployed successfully!")
    print("=" * 55)

    print("\nRun `python3 deploy.py --action status` to verify.\n")


def teardown():
    """Delete all resources in reverse order."""
    print("\n" + "=" * 55)
    print("  TEARING DOWN MULTI-TIER WEBAPP")
    print("=" * 55 + "\n")

    for label, path in reversed(MANIFESTS):
        print(f"[→] Removing {label}")
        kubectl_delete(path)

    # Delete namespace last
    print("\n[→] Deleting namespace...")
    run(f"kubectl delete namespace {NAMESPACE} --ignore-not-found=true")

    print("\n✅ Teardown complete.\n")


def status():
    """Print current status of pods and services."""
    print("\n" + "=" * 55)
    print(f"  STATUS — namespace: {NAMESPACE}")
    print("=" * 55)

    print("\n[Pods]")
    _, out, _ = run(f"kubectl get pods -n {NAMESPACE} -o wide", check=False)
    print(out or "  (none found)")

    print("\n[Services]")
    _, out, _ = run(f"kubectl get services -n {NAMESPACE}", check=False)
    print(out or "  (none found)")

    print("\n[Gateway]")
    _, out, _ = run(f"kubectl get gateway,httproute -n {NAMESPACE}", check=False)
    print(out or "  (none found)")

    print("\n[Certificates]")
    _, out, _ = run(f"kubectl get certificate -n {NAMESPACE}", check=False)
    print(out or "  (none found)")

    print("\n[HPA]")
    _, out, _ = run(f"kubectl get hpa -n {NAMESPACE}", check=False)
    print(out or "  (none found)")
    print()


# ─────────────────────────────────────────────
# ENTRYPOINT
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="K8s Multi-Tier Webapp Deployer")
    parser.add_argument(
        "--action",
        choices=["deploy", "teardown", "status"],
        required=True,
        help="Action to perform"
    )
    args = parser.parse_args()

    actions = {
        "deploy":   deploy,
        "teardown": teardown,
        "status":   status,
    }
    actions[args.action]()


if __name__ == "__main__":
    main()
