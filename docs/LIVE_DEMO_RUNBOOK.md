# Live Demo Runbook: Secure CI/CD and Automated Rollback

Use this as the step-by-step guide for the examiner demonstration. It covers the GitHub verification workflow, local security gates, a healthy blue-green release, a controlled failure, rollback, and the measurements to record.

**Important:** use real output from the current source revision. Do not present old artifacts or expected output as a new result.

## One-command local demonstration

Run this from the project folder. It runs the source and policy checks, builds and scans the image, creates the SBOM, deploys a healthy release, runs the controlled HTTP 503 trial, confirms rollback, checks the live services, and saves logs and screenshots under a timestamped `artifacts/examiner-demo/` folder.

```bash
bash master_script.sh
```

The default uses the existing Trivy database cache so the examiner demo does not wait on a registry download. Use `bash master_script.sh --refresh-trivy` to refresh the database before scanning. If Docker requires elevated access, use `DOCKER_CMD="sudo docker" bash master_script.sh`.

The script completes the local release flow. A GitHub Actions deployment is separate and requires a configured self-hosted runner.

## Project links

- Project repository: [shivanand-maurya/cicd-pipeline-rollback](https://github.com/shivanand-maurya/cicd-pipeline-rollback)
- Docker Engine on Ubuntu: [official installation guide](https://docs.docker.com/engine/install/ubuntu/)
- GitHub self-hosted runner setup: [official add-runner guide](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners)
- GitHub runner as a Linux service: [official service guide](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/configure-the-application)
- GitHub Actions runner security: [official secure-use guide](https://docs.github.com/en/actions/reference/security/secure-use)

## 1. Start with a clean checkout

Some local project files may have been temporarily removed or changed. Use a fresh clone so the demo starts from the committed GitHub version.

```bash
mkdir -p ~/MTechProjects
cd ~/MTechProjects
git clone https://github.com/shivanand-maurya/cicd-pipeline-rollback.git cicd-live-demo
cd cicd-live-demo
git status --short --branch
git rev-parse --short HEAD
```

The status should show a clean checkout before running. If `cicd-live-demo` already exists, choose another new directory name rather than mixing it with a temporary working copy.

## 2. Check the machine prerequisites

The project needs Git, Python 3.14 to match the current Actions workflow, Docker Engine, and the Docker Compose plugin. Follow Docker's official Ubuntu guide above if Docker is missing. Do not install Docker by running an unreviewed convenience script on a machine that holds important data.

```bash
git --version
python3 --version
docker version
docker compose version
docker info
```

The local release stack uses ports `5000`, `8000`, `8081`, and `9090`. Check that these ports are available before the demo. Docker commands may need `sudo` if the current account does not have permission.

```bash
ss -ltn | grep -E ':(5000|8000|8081|9090)\b' || true
```

The verification and deployment scripts support a Docker command prefix if needed:

```bash
DOCKER_CMD="sudo docker" bash scripts/verify.sh
DOCKER_CMD="sudo docker" python3 scripts/deploy_release.py --help
```

Use the same Docker access method for verification and deployment. If the runner or account cannot reach Docker, stop and fix that before continuing.

## 3. Prepare Python and run the tests

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
```

Save the terminal output. Record the commit and the test summary exactly as printed; do not fill in a pass count unless the command reports it.

## 4. Run every local verification gate

The verification script runs Gitleaks, Semgrep, pytest, OPA policy tests, the Docker image build, Trivy, SPDX SBOM generation, and the OPA release decision. Its output files are created under the ignored local `artifacts/` directory.

```bash
mkdir -p artifacts
set -o pipefail
date -Is | tee artifacts/demo-start.txt
git rev-parse HEAD | tee artifacts/demo-commit.txt
bash scripts/verify.sh 2>&1 | tee artifacts/verification-run.log
```

If Docker permission is denied, rerun only the verification command as:

```bash
DOCKER_CMD="sudo docker" bash scripts/verify.sh 2>&1 | tee artifacts/verification-run.log
```

Read the generated summary and confirm that its commit is the same as `git rev-parse HEAD`:

```bash
cat artifacts/verification.json
ls -lh artifacts/verification.json artifacts/trivy.json \
  artifacts/sbom.spdx.json artifacts/release-evidence.json
```

The verification record should show `gitleaks`, `semgrep`, `tests`, and `trivy` as `passed`, and `opa` as `allowed`. If a gate fails, capture the failure, fix the cause, and rerun verification before deployment.

Use this small command to count Trivy findings and SBOM packages without pasting the large JSON files into the report:

```bash
python3 - <<'PY'
import json

scan = json.load(open("artifacts/trivy.json", encoding="utf-8"))
vulnerabilities = [
    item
    for result in scan.get("Results", [])
    for item in (result.get("Vulnerabilities") or [])
]
for severity in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"):
    print(f"{severity}: {sum(v.get('Severity') == severity for v in vulnerabilities)}")

sbom = json.load(open("artifacts/sbom.spdx.json", encoding="utf-8"))
print("SPDX version:", sbom.get("spdxVersion"))
print("SBOM package count:", len(sbom.get("packages") or []))
PY
```

Keep the raw `trivy.json`, `sbom.spdx.json`, `release-evidence.json`, and `verification.json` with the final evidence. They are local ignored artifacts, so they are not pushed to Git by this guide.

## 5. Check the GitHub Actions verification run

The workflow starts automatically on a push to `main` or a pull request. In the GitHub repository, open **Actions → CI security and image verification** and inspect the latest run.

Capture the `verify` job and its uploaded `release-security-evidence-<commit>` artifact. The workflow's `deploy` job only runs for a push to `main` and needs a self-hosted runner.

### Runner safety and setup

This repository is public. GitHub recommends using self-hosted runners with private repositories because code from forks can potentially reach a runner through pull request workflows. The current workflow sends pull request verification to GitHub-hosted Ubuntu, and only permits the deployment job on a push to `main`; still, do not attach an everyday personal machine to the public repository as a runner.

For the examiner's local end-to-end demonstration, use the local deployment steps in Sections 6 and 7. If the examiner specifically needs the GitHub Actions `deploy` job to run, first use a private repository or a disposable isolated VM and follow GitHub's official runner guide:

1. Open the repository's **Settings → Actions → Runners → New self-hosted runner**.
2. Select Linux and the machine architecture.
3. Run the download and configuration commands shown by GitHub on the isolated runner machine. The registration token is temporary; never put it in this repository, this runbook, or screenshots.
4. Ensure the runner service account can use Docker, then start the runner. In the runner directory, GitHub documents `./svc.sh install` and `sudo ./svc.sh start` for installing and starting the Linux service.
5. Confirm the runner shows **Idle** in **Settings → Actions → Runners**.
6. Push a trusted commit to `main`, then capture the Actions run showing `verify` and `deploy`.

Do not claim that remote deployment ran if the deploy job is queued, skipped, or unavailable. A successful local deployment still demonstrates the controller, Compose services, Nginx switch, Prometheus observation, and rollback.

## 6. Run a healthy blue-green release locally

Keep the same checkout and do not edit or add non-ignored files after verification. The deployment controller checks the verified image, commit, and source fingerprint. If any of them changed, run Section 4 again.

```bash
RUN_IMAGE=$(python3 -c 'import json; print(json.load(open("artifacts/verification.json"))["image"])')
RUN_COMMIT=$(python3 -c 'import json; print(json.load(open("artifacts/verification.json"))["commit"])')
printf 'image=%s\ncommit=%s\n' "$RUN_IMAGE" "$RUN_COMMIT"
python3 scripts/deploy_release.py --image "$RUN_IMAGE" \
  --commit "$RUN_COMMIT" --window 60 2>&1 | tee artifacts/healthy-deployment.log
```

If Docker needs `sudo`, run:

```bash
DOCKER_CMD="sudo docker" python3 scripts/deploy_release.py \
  --image "$RUN_IMAGE" --commit "$RUN_COMMIT" --window 60 \
  2>&1 | tee artifacts/healthy-deployment.log
```

The command starts the release manager, Prometheus, blue/green app containers, and Nginx. It performs candidate checks, switches traffic, and monitors for 60 seconds. A successful run prints the active color and version.

Check the live endpoints and dashboard:

```bash
curl -i http://127.0.0.1:8081/health
curl -s http://127.0.0.1:8081/version
curl -s http://127.0.0.1:8081/metrics | head
curl -s http://127.0.0.1:8000/api/releases | python3 -m json.tool
```

Open these pages in a browser:

- App through Nginx: <http://127.0.0.1:8081>
- Release manager dashboard: <http://127.0.0.1:8000>
- Prometheus: <http://127.0.0.1:9090>

Capture the successful command output, `/version` response, and dashboard row with status `healthy`.

## 7. Demonstrate a controlled failure and rollback

Run this only after Section 6 produced a healthy release. It sets the next candidate to return HTTP 503 at `/`, so Prometheus can detect a high 5xx rate after traffic switches. The candidate's health endpoint still passes, allowing the live monitoring and rollback path to be demonstrated.

```bash
set +e
RUN_IMAGE=$(python3 -c 'import json; print(json.load(open("artifacts/verification.json"))["image"])')
RUN_COMMIT=$(python3 -c 'import json; print(json.load(open("artifacts/verification.json"))["commit"])')
CANDIDATE_TEST_MODE=errors python3 scripts/deploy_release.py \
  --image "$RUN_IMAGE" --commit "$RUN_COMMIT" --window 120 \
  2>&1 | tee artifacts/rollback-demo.log
ROLLBACK_RC=${PIPESTATUS[0]}
set -e
printf 'rollback command exit code: %s (2 is expected for a completed rollback)\n' "$ROLLBACK_RC"
```

Expected evidence in the output:

- Monitoring sample lines with request count, 5xx error rate, and p95 latency.
- The runtime threshold was exceeded for the configured consecutive samples.
- `Rollback complete. Previous version is active: ...`
- Exit code `2`. In this project, this is the controller's return code for a completed rollback; it is not a failed rollback.

Confirm that traffic is back on the previous version and that the manager recorded `rolled_back`:

```bash
curl -s http://127.0.0.1:8081/version
curl -s http://127.0.0.1:8000/api/releases | python3 -c '
import json, sys
rows = json.load(sys.stdin)
for row in rows[:5]:
    print({key: row.get(key) for key in (
        "id", "status", "commit_sha", "error_rate", "p95_latency_ms",
        "observation_seconds", "rollback_reason")})
'
```

Capture the rollback log, the final `/version` response, and the `rolled_back` row in the dashboard. The default demonstration thresholds are 5% maximum 5xx, 1000 ms maximum p95, at least 5 requests, and 2 consecutive bad samples. They are lab settings, not universal service targets.

## 8. Record empirical results

Record actual values from each trial. One healthy run and one controlled rollback are good for a live demo; for the report, repeat each trial at least three times if time allows.

| Measurement | Where to get it | Record actual value |
| --- | --- | --- |
| Date, machine, and Git commit | `date -Is`, `hostname`, `git rev-parse HEAD` | Fill after run |
| Application and OPA test counts | pytest and OPA test output | Fill after run |
| Gitleaks and Semgrep result | `verification-run.log` | Fill after run |
| Trivy findings by severity | `trivy.json` summary command above | Fill after run |
| SBOM SPDX version and package count | `sbom.spdx.json` summary command above | Fill after run |
| OPA decision | `verification.json` and verification log | Fill after run |
| Healthy release active color and ID | deployment log and dashboard | Fill after run |
| Runtime 5xx rate and p95 samples | monitoring lines in deployment log | Fill after run |
| Rollback observation time and reason | rollback log and latest manager release row | Fill after run |
| Total deploy command duration | time the command externally or record start/end times | Fill after run |

Keep **observation time** (time until the controller decides to roll back) separate from **total command duration** (the complete process). Report both with their definitions.

## 9. Examiner demonstration order

1. Show the GitHub Actions `verify` job and its evidence artifact.
2. Show the current commit and fresh local test/verification output.
3. Show the Trivy/SBOM summary and OPA allow decision.
4. Open the app, Prometheus, and release manager dashboard.
5. Run a healthy blue-green release and show the `healthy` record.
6. Run the controlled error release and explain the 5xx/p95 samples.
7. Show Nginx serving the previous version and the manager's `rolled_back` record.
8. Present the measured values and state any runner limitation honestly.

## 10. Troubleshooting before the examiner arrives

| Symptom | Check or action |
| --- | --- |
| `docker: permission denied` | Confirm `docker info` works. Use the same `DOCKER_CMD="sudo docker"` prefix for both verification and deployment if needed. |
| Verification evidence mismatch | Run `bash scripts/verify.sh` again after any source or non-ignored file change. Then use the image and commit from the new `verification.json`. |
| Port already in use | Stop the process using port 5000, 8000, 8081, or 9090, then retry. Keep these services bound to localhost. |
| Candidate health check fails | Inspect `docker compose -f deploy/compose.release.yaml ps` and candidate container logs. Do not continue to the rollback demo until a normal healthy deployment succeeds. |
| Rollback says not enough requests | Keep the 60-second window and default 10-second interval, then retry while watching the Prometheus and monitor output. The controller requires at least five requests. |
| GitHub `deploy` job stays queued | The workflow needs an online self-hosted runner with Docker access. Do not describe a queued job as a completed deployment. Use the local release command for the demo. |

## Evidence to bring to the examiner

- Screenshot of the GitHub Actions verification job and uploaded artifact.
- Screenshot of pytest and the full local verification output.
- Fresh `verification.json`, Trivy report, SPDX SBOM, and OPA evidence files.
- Screenshot of the app and release manager dashboard after a healthy release.
- Screenshot of the monitor output and dashboard after the controlled rollback.
- A filled results table with the actual commit, scan counts, timings, p95, 5xx rate, and rollback reason.
