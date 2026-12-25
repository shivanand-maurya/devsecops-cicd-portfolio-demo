#!/usr/bin/env bash
# Run the local verification, healthy deployment, controlled rollback, and evidence capture.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

usage() {
  cat <<'EOF'
Usage: bash master_script.sh [--cached-trivy | --refresh-trivy]

Default: use the local Trivy database cache so the demo does not wait on a registry download.
Use --refresh-trivy to download the latest database before scanning.
Optional: set DOCKER_CMD="sudo docker" when Docker requires sudo.
EOF
}

TRIVY_MODE=cached
case "${1:-}" in
  "") ;;
  --cached-trivy) TRIVY_MODE=cached ;;
  --refresh-trivy) TRIVY_MODE=refresh ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

DOCKER_CMD="${DOCKER_CMD:-docker}"
TRAFFIC_PID=""
stop_traffic() {
  if [[ -n "$TRAFFIC_PID" ]]; then
    kill "$TRAFFIC_PID" 2>/dev/null || true
    wait "$TRAFFIC_PID" 2>/dev/null || true
    TRAFFIC_PID=""
  fi
}
start_traffic() {
  stop_traffic
  (
    while true; do
      curl --max-time 2 -fsS http://127.0.0.1:8081/ >/dev/null 2>&1 || true
      sleep 1
    done
  ) &
  TRAFFIC_PID=$!
  echo 'Background demo traffic started (about one request per second).'
}
trap stop_traffic EXIT

for tool in python3 curl git; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Required tool missing: $tool" >&2; exit 2; }
done
command -v docker >/dev/null 2>&1 || [[ "$DOCKER_CMD" == *docker* ]] || {
  echo "Docker command not found: $DOCKER_CMD" >&2; exit 2;
}
$DOCKER_CMD info >/dev/null 2>&1 || {
  echo "Docker is unavailable. Start Docker or set DOCKER_CMD=\"sudo docker\"." >&2
  exit 2
}

RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
RUN_DIR="$ROOT_DIR/artifacts/examiner-demo/$RUN_ID"
mkdir -p "$RUN_DIR"
COMMIT="$(git rev-parse HEAD)"
printf '%s\n' "$(date -Is)" > "$RUN_DIR/start-time.txt"
printf '%s\n' "$COMMIT" > "$RUN_DIR/commit.txt"

printf '\n=== Secure CI/CD examiner demo ===\n'
printf 'Commit: %s\n' "$COMMIT"
printf 'Evidence folder: %s\n' "$RUN_DIR"
if [[ "$TRIVY_MODE" == cached ]]; then
  echo 'Trivy mode: local cached database (refresh skipped)'
  TRIVY_SKIP_DB_UPDATE=1 DOCKER_CMD="$DOCKER_CMD" \
    bash scripts/verify.sh 2>&1 | tee "$RUN_DIR/verification.log"
else
  echo 'Trivy mode: download/refresh database'
  TRIVY_SKIP_DB_UPDATE=0 DOCKER_CMD="$DOCKER_CMD" \
    bash scripts/verify.sh 2>&1 | tee "$RUN_DIR/verification.log"
fi

RUN_IMAGE="$(python3 -c 'import json; print(json.load(open("artifacts/verification.json"))["image"])')"
VERIFIED_COMMIT="$(python3 -c 'import json; print(json.load(open("artifacts/verification.json"))["commit"])')"
if [[ "$VERIFIED_COMMIT" != "$COMMIT" ]]; then
  echo "Verification commit does not match the checkout; stopping before deployment." >&2
  exit 1
fi
printf 'Verified image: %s\n' "$RUN_IMAGE"

printf '\n=== Healthy blue-green release (60 second observation window) ===\n'
start_traffic
set +e
DOCKER_CMD="$DOCKER_CMD" python3 scripts/deploy_release.py \
  --image "$RUN_IMAGE" --commit "$COMMIT" --window 60 \
  2>&1 | tee "$RUN_DIR/healthy-deployment.log"
HEALTHY_RC=${PIPESTATUS[0]}
set -e
if [[ "$HEALTHY_RC" -ne 0 ]]; then
  echo "Healthy deployment failed with exit code $HEALTHY_RC. See $RUN_DIR/healthy-deployment.log" >&2
  exit "$HEALTHY_RC"
fi
stop_traffic

printf '\n=== Controlled HTTP 503 trial and automatic rollback ===\n'
start_traffic
set +e
CANDIDATE_TEST_MODE=errors DOCKER_CMD="$DOCKER_CMD" \
  python3 scripts/deploy_release.py --image "$RUN_IMAGE" \
  --commit "$COMMIT" --window 120 \
  2>&1 | tee "$RUN_DIR/rollback-demo.log"
ROLLBACK_RC=${PIPESTATUS[0]}
set -e
printf 'rollback_exit_code=%s\n' "$ROLLBACK_RC" | tee -a "$RUN_DIR/rollback-demo.log"
if [[ "$ROLLBACK_RC" -ne 2 ]]; then
  echo "Expected exit code 2 for completed rollback; got $ROLLBACK_RC." >&2
  exit 1
fi
stop_traffic

printf '\n=== Final live endpoint checks ===\n'
curl -fsS http://127.0.0.1:8081/version | tee "$RUN_DIR/final-version.json"
printf '\n'
curl -fsS http://127.0.0.1:8000/api/releases > "$RUN_DIR/final-releases.json"
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up' > "$RUN_DIR/prometheus-up.json"
python3 - "$COMMIT" "$RUN_DIR/final-version.json" "$RUN_DIR/final-releases.json" "$RUN_DIR/prometheus-up.json" <<'PY'
import json
import sys

commit, version_path, releases_path, prometheus_path = sys.argv[1:]
version = json.load(open(version_path, encoding="utf-8"))
releases = json.load(open(releases_path, encoding="utf-8"))
prometheus = json.load(open(prometheus_path, encoding="utf-8"))
expected_version = commit[:12]
if version.get("version") != expected_version:
    raise SystemExit(f"Unexpected active version: {version.get('version')}; expected {expected_version}")
if not releases or releases[0].get("status") != "rolled_back":
    raise SystemExit("Latest release-manager record is not rolled_back")
rows = prometheus.get("data", {}).get("result", [])
if prometheus.get("status") != "success" or len(rows) < 2 or any(float(r["value"][1]) != 1 for r in rows):
    raise SystemExit("Prometheus does not report both application targets up")
print(f"Active version: {version['version']} (release {version['release_id']})")
print(f"Latest release: {releases[0]['status']} (ID {releases[0]['id']})")
print("Prometheus: both blue and green targets are up")
PY

BROWSER=""
for candidate in google-chrome chromium chromium-browser; do
  if command -v "$candidate" >/dev/null 2>&1; then BROWSER="$candidate"; break; fi
done
if [[ -n "$BROWSER" ]]; then
  mkdir -p "$RUN_DIR/screenshots"
  "$BROWSER" --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
    --window-size=1440,1100 --screenshot="$RUN_DIR/screenshots/release-manager.png" \
    http://127.0.0.1:8000/ >/dev/null 2>&1
  "$BROWSER" --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
    --window-size=1440,1000 --screenshot="$RUN_DIR/screenshots/application-version.png" \
    http://127.0.0.1:8081/version >/dev/null 2>&1
  "$BROWSER" --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
    --virtual-time-budget=10000 --run-all-compositor-stages-before-draw \
    --window-size=1440,1000 --screenshot="$RUN_DIR/screenshots/prometheus-up.png" \
    'http://127.0.0.1:9090/graph?g0.expr=up&g0.tab=0&g0.range_input=1h' >/dev/null 2>&1
  echo "Screenshots saved under $RUN_DIR/screenshots/"
else
  echo 'Chrome/Chromium not found; open these live pages manually:'
  echo '  http://127.0.0.1:8081/version'
  echo '  http://127.0.0.1:8000/'
  echo '  http://127.0.0.1:9090/graph?g0.expr=up'
fi

printf '\nAll local demo stages completed. Logs and raw endpoint evidence: %s\n' "$RUN_DIR"
printf 'GitHub Actions deployment is separate and requires a configured self-hosted runner.\n'
