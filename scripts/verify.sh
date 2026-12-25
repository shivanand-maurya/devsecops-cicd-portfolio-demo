#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

IMAGE_TAG="${IMAGE_TAG:-managed-app:local-$(git rev-parse --short HEAD 2>/dev/null || echo working-tree)}"
REPORT_DIR="${REPORT_DIR:-$ROOT_DIR/artifacts}"
DOCKER_CMD="${DOCKER_CMD:-docker}"
mkdir -p "$REPORT_DIR"

for tool in docker python3; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Required tool missing: $tool" >&2; exit 2; }
done

echo "[1/6] Scanning source for secrets with Gitleaks"
$DOCKER_CMD run --rm -v "$ROOT_DIR:/src:ro" ghcr.io/gitleaks/gitleaks:latest \
  dir --redact /src

echo "[2/6] Scanning Python source with Semgrep"
$DOCKER_CMD run --rm -v "$ROOT_DIR:/src:ro" semgrep/semgrep:latest \
  semgrep scan --config /src/security/semgrep.yml --error /src

echo "[3/6] Running unit and policy tests"
if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
  "$ROOT_DIR/.venv/bin/python" -m pytest -q
else
  python3 -m pip install -r requirements.txt
  python3 -m pytest -q
fi
$DOCKER_CMD run --rm -v "$ROOT_DIR:/work:ro" -w /work \
  openpolicyagent/opa:latest test policy/ -v

echo "[4/6] Building managed application image: $IMAGE_TAG"
$DOCKER_CMD build --tag "$IMAGE_TAG" .

echo "[5/6] Scanning image with Trivy and generating SPDX SBOM"
TRIVY_DB_FLAGS=()
if [[ "${TRIVY_SKIP_DB_UPDATE:-0}" == "1" ]]; then
  echo "Using the existing Trivy database cache (database refresh skipped)"
  TRIVY_DB_FLAGS+=(--skip-db-update=true --skip-java-db-update=true)
fi
$DOCKER_CMD run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  -v trivy-cache:/root/.cache/trivy \
  -v "$REPORT_DIR:/reports" aquasec/trivy:latest \
  image "${TRIVY_DB_FLAGS[@]}" --scanners vuln --format json \
  --output /reports/trivy.json "$IMAGE_TAG"
$DOCKER_CMD run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  -v trivy-cache:/root/.cache/trivy \
  -v "$REPORT_DIR:/reports" aquasec/trivy:latest \
  image --format spdx-json --output /reports/sbom.spdx.json "$IMAGE_TAG"

echo "[6/6] Enforcing OPA release policy"
python3 scripts/build_policy_input.py \
  --trivy "$REPORT_DIR/trivy.json" \
  --sbom "$REPORT_DIR/sbom.spdx.json" \
  --output "$REPORT_DIR/release-evidence.json"
$DOCKER_CMD run --rm -v "$ROOT_DIR:/work:ro" -w /work \
  openpolicyagent/opa:latest eval --fail-defined --format pretty \
  --data policy/release.rego --input artifacts/release-evidence.json \
  'data.release_manager.deny[_]'

SOURCE_SHA="$(git rev-parse HEAD 2>/dev/null || echo unknown)"
SOURCE_FINGERPRINT="$(python3 scripts/source_fingerprint.py)"
python3 - "$REPORT_DIR/verification.json" "$IMAGE_TAG" "$SOURCE_SHA" "$SOURCE_FINGERPRINT" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

path, image, commit, fingerprint = sys.argv[1:]
evidence = {
    "image": image,
    "commit": commit,
    "source_fingerprint": fingerprint,
    "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "gitleaks": "passed",
    "semgrep": "passed",
    "tests": "passed",
    "trivy": "passed",
    "opa": "allowed",
    "sbom": "sbom.spdx.json",
}
Path(path).write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
PY

echo "All pre-deployment checks passed. Image: $IMAGE_TAG"
