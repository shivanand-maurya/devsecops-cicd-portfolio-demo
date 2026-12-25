#!/usr/bin/env python3
"""Deploy a verified image using local blue/green switching and monitored rollback."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import shlex
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
DOCKER = shlex.split(os.getenv("DOCKER_CMD", "docker"))
PROXY_URL = f"http://127.0.0.1:{os.getenv('PROXY_PORT', '8081')}"
COMPOSE = DOCKER + ["compose", "--env-file", str(DEPLOY / "release.env"),
                    "-f", str(DEPLOY / "compose.release.yaml")]


def request(url, method="GET", payload=None, timeout=4, parse_json=True):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read()
        if not raw:
            return None
        return json.loads(raw) if parse_json else raw


def command(args, check=True, capture=False):
    if args and args[0] == "docker":
        args = DOCKER + args[1:]
    return subprocess.run(args, cwd=ROOT, check=check, text=True,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None)


def wait_http(url, attempts=30):
    for _ in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=4):
                return
        except Exception:
            time.sleep(2)
    raise RuntimeError(f"Service did not become ready: {url}")


def query(expr):
    url = "http://127.0.0.1:9090/api/v1/query?" + urllib.parse.urlencode({"query": expr})
    result = request(url)
    if result.get("status") != "success":
        raise RuntimeError(f"Prometheus query failed: {expr}")
    rows = result.get("data", {}).get("result", [])
    return float(rows[0]["value"][1]) if rows else 0.0


def set_upstream(color, expected_version, expected_release_id):
    (DEPLOY / "active-upstream.inc").write_text(
        f"upstream active_backend {{\n    server app-{color}:5000;\n}}\n", encoding="utf-8")
    command(COMPOSE + ["exec", "-T", "proxy", "nginx", "-s", "reload"])
    for _ in range(20):
        try:
            observed = request(f"{PROXY_URL}/version")
            if (observed.get("version") == expected_version
                    and observed.get("release_id") == expected_release_id):
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError(f"Proxy did not switch to {color}/{expected_version}")


def patch_release(release_id, status, message, **fields):
    request(f"http://127.0.0.1:8000/api/releases/{release_id}", "PATCH",
            {"status": status, "message": message, **fields})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default=os.getenv("IMAGE_TAG", "release-manager-managed-app:local"))
    parser.add_argument("--version-label", help="Runtime version override for an isolated chaos demo")
    parser.add_argument("--commit", default=subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
    parser.add_argument("--window", type=int, default=60, help="monitoring window in seconds")
    parser.add_argument("--interval", type=int, default=10, help="seconds between measurements")
    parser.add_argument("--max-error-rate", type=float, default=0.05)
    parser.add_argument("--max-p95-ms", type=float, default=1000)
    parser.add_argument("--min-requests", type=float, default=5)
    parser.add_argument("--bad-samples", type=int, default=2)
    args = parser.parse_args()
    candidate_version = args.version_label or args.commit[:12]
    if args.window < args.interval or args.interval < 5:
        parser.error("window must be >= interval and interval must be at least 5 seconds")

    evidence_path = ROOT / "artifacts" / "verification.json"
    if not evidence_path.exists():
        raise RuntimeError("No artifacts/verification.json. Run scripts/verify.sh first.")
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    fingerprint = subprocess.check_output(
        [sys.executable, "scripts/source_fingerprint.py"], cwd=ROOT, text=True
    ).strip()
    if (evidence.get("image") != args.image or evidence.get("commit") != args.commit
            or evidence.get("source_fingerprint") != fingerprint):
        raise RuntimeError("Verification evidence image, commit, or current source tree does not match this deployment; rerun verification")
    if any(evidence.get(key) not in expected for key, expected in {
        "gitleaks": {"passed"}, "semgrep": {"passed"}, "tests": {"passed"},
        "trivy": {"passed"}, "opa": {"allowed"},
    }.items()):
        raise RuntimeError("Verification evidence is incomplete or has a failed gate")

    state_path = DEPLOY / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {
        "active": "blue", "version": "baseline", "image": args.image,
        "release_id": "baseline",
    }
    old = state["active"]
    candidate = "green" if old == "blue" else "blue"
    release_id = uuid.uuid4().hex[:12]
    upstream_path = DEPLOY / "active-upstream.inc"
    if not upstream_path.exists():
        upstream_path.write_text(
            f"upstream active_backend {{\n    server app-{old}:5000;\n}}\n",
            encoding="utf-8",
        )
    (DEPLOY / "release.env").write_text(
        f"BLUE_IMAGE={state.get('image', args.image) if old == 'blue' else args.image}\n"
        f"GREEN_IMAGE={state.get('image', args.image) if old == 'green' else args.image}\n"
        f"BLUE_VERSION={state.get('version', 'baseline') if old == 'blue' else candidate_version}\n"
        f"GREEN_VERSION={state.get('version', 'baseline') if old == 'green' else candidate_version}\n"
        f"BLUE_RELEASE_ID={state.get('release_id', 'baseline') if old == 'blue' else release_id}\n"
        f"GREEN_RELEASE_ID={state.get('release_id', 'baseline') if old == 'green' else release_id}\n"
        f"BLUE_TEST_MODE={os.getenv('CANDIDATE_TEST_MODE', 'normal') if candidate == 'blue' else 'normal'}\n"
        f"GREEN_TEST_MODE={os.getenv('CANDIDATE_TEST_MODE', 'normal') if candidate == 'green' else 'normal'}\n",
        encoding="utf-8")

    command(COMPOSE + ["up", "-d", "release-manager", "prometheus", "app-blue", "app-green", "proxy"])
    wait_http("http://127.0.0.1:8000/health")
    wait_http("http://127.0.0.1:9090/-/ready")
    wait_http(f"{PROXY_URL}/version")
    command(COMPOSE + ["up", "-d", f"app-{candidate}"])
    for _ in range(40):
        inspect = command(["docker", "inspect", "--format", "{{.State.Health.Status}}",
                           f"release-platform-app-{candidate}-1"], check=False, capture=True)
        if inspect.returncode == 0 and inspect.stdout.strip() == "healthy":
            break
        time.sleep(2)
    else:
        raise RuntimeError("Candidate container did not become healthy")
    # Smoke-test the candidate directly before switching public traffic.
    candidate_check = command(["docker", "compose", "-f", str(DEPLOY / "compose.release.yaml"),
                               "exec", "-T", f"app-{candidate}", "python", "-c",
                               "import json,urllib.request; b='http://127.0.0.1:5000'; assert urllib.request.urlopen(b+'/health').status == 200; d=json.load(urllib.request.urlopen(b+'/version')); print(d['version']+'|'+d['release_id'])"],
                              capture=True)
    if candidate_check.stdout.strip() != f"{candidate_version}|{release_id}":
        raise RuntimeError("Candidate version smoke test failed")

    release = request("http://127.0.0.1:8000/api/releases", "POST", {
        "app_name": "managed-app", "commit_sha": args.commit, "image_tag": args.image,
        "status": "deploying", "message": f"Candidate {candidate} passed pre-switch health check",
    })
    manager_release_id = release["id"]
    try:
        set_upstream(candidate, candidate_version, release_id)
    except RuntimeError as exc:
        set_upstream(old, state.get("version", "baseline"),
                     state.get("release_id", "baseline"))
        patch_release(manager_release_id, "failed", str(exc))
        raise
    patch_release(manager_release_id, "monitoring", f"Traffic switched to {candidate}; observing {args.window}s")

    bad_count = 0
    samples = max(1, args.window // args.interval)
    last = {"error_rate": 0.0, "p95_ms": 0.0, "requests": 0.0}
    for sample in range(samples):
        try:
            # The public homepage is HTML in normal mode and returns HTTP 503 in
            # the controlled failure mode. Monitoring only needs to send traffic.
            request(f"{PROXY_URL}/", parse_json=False)
        except urllib.error.HTTPError:
            pass
        time.sleep(args.interval)
        job = f"managed-{candidate}"
        total = query(f'sum(increase(http_requests_total{{job="{job}",release_id="{release_id}"}}[1m]))')
        errors = query(f'sum(increase(http_requests_total{{job="{job}",release_id="{release_id}",status_code=~"5.."}}[1m]))')
        p95_seconds = query(f'histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{{job="{job}",release_id="{release_id}"}}[1m])))')
        error_rate = errors / total if total > 0 else 0.0
        p95_ms = p95_seconds * 1000
        last = {"error_rate": error_rate, "p95_ms": p95_ms, "requests": total}
        bad = total >= args.min_requests and (error_rate > args.max_error_rate or p95_ms > args.max_p95_ms)
        bad_count = bad_count + 1 if bad else 0
        print(f"monitor {sample + 1}/{samples}: requests={total:.0f} errors={error_rate:.1%} p95={p95_ms:.0f}ms")
        if bad_count >= args.bad_samples:
            reason = f"Runtime threshold exceeded for {bad_count} consecutive samples"
            patch_release(manager_release_id, "degraded", reason, error_rate=error_rate,
                          p95_latency_ms=p95_ms, observation_seconds=(sample + 1) * args.interval,
                          rollback_reason=reason)
            patch_release(manager_release_id, "rolling_back", "Switching traffic back to previous healthy release",
                          error_rate=error_rate, p95_latency_ms=p95_ms,
                          observation_seconds=(sample + 1) * args.interval, rollback_reason=reason)
            set_upstream(old, state.get("version", "baseline"), state.get("release_id", "baseline"))
            patch_release(manager_release_id, "rolled_back", f"Rolled back to {old}: {reason}",
                          error_rate=error_rate, p95_latency_ms=p95_ms,
                          observation_seconds=(sample + 1) * args.interval, rollback_reason=reason)
            print(f"Rollback complete. Previous version is active: {state.get('version', 'baseline')}")
            return 2
    if last["requests"] < args.min_requests or bad_count > 0:
        if last["requests"] < args.min_requests:
            reason = (f"Monitoring inconclusive: only {last['requests']:.0f} requests observed; "
                      f"{args.min_requests:.0f} required")
        else:
            reason = (f"Monitoring ended after {bad_count} bad sample(s); "
                      "there was not enough time to confirm recovery")
        patch_release(manager_release_id, "degraded", reason, error_rate=last["error_rate"],
                      p95_latency_ms=last["p95_ms"], observation_seconds=samples * args.interval,
                      rollback_reason=reason)
        patch_release(manager_release_id, "rolling_back", "Restoring previous release because monitoring lacked enough traffic",
                      error_rate=last["error_rate"], p95_latency_ms=last["p95_ms"],
                      observation_seconds=samples * args.interval, rollback_reason=reason)
        set_upstream(old, state.get("version", "baseline"), state.get("release_id", "baseline"))
        patch_release(manager_release_id, "rolled_back", reason, error_rate=last["error_rate"],
                      p95_latency_ms=last["p95_ms"], observation_seconds=samples * args.interval,
                      rollback_reason=reason)
        print(f"Rollback complete. Previous version is active: {state.get('version', 'baseline')}")
        return 2
    patch_release(manager_release_id, "healthy", "Post-switch monitoring passed",
                  error_rate=last["error_rate"], p95_latency_ms=last["p95_ms"],
                  observation_seconds=samples * args.interval)
    state_path.write_text(json.dumps({"active": candidate, "version": candidate_version,
                                      "image": args.image, "release_id": release_id}, indent=2) + "\n")
    print(f"Release {manager_release_id} healthy. Active color={candidate}, version={candidate_version}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, subprocess.CalledProcessError, urllib.error.URLError) as exc:
        print(f"deployment failed: {exc}", file=sys.stderr)
        sys.exit(1)
