# Automated CI/CD Pipeline with Security Gates and Runtime Rollback

This M.Tech project demonstrates an end-to-end, self-hosted release pipeline for a small Flask application. It checks source code before image build (Gitleaks and Semgrep), runs unit and OPA policy tests, builds a Docker image, scans it with Trivy, generates an SPDX SBOM, and blocks images that fail policy. A local release manager records releases. Blue-green deployment switches Nginx traffic only after the candidate is healthy; Prometheus watches post-switch error rate and p95 latency and the controller restores the prior color after sustained degradation.

## Run locally

Requirements: Git, Python 3, Docker Engine and Docker Compose plugin. Docker commands may need `sudo` on Linux. `requirements.txt` is the single dependency file for the application and tests. It includes pytest, so the Docker images also install the test package.

Run the complete local demonstration with one command:

```bash
bash master_script.sh
```

This runs verification, image scanning, SBOM generation, OPA policy evaluation, a healthy release, a controlled failure, rollback, endpoint checks, and screenshot capture. It uses the local Trivy database cache by default. To refresh the database before scanning, run `bash master_script.sh --refresh-trivy`.

The first verify run downloads scanner and base images. The local dashboard is at `http://127.0.0.1:8000`; the application is at `http://127.0.0.1:8081`; Prometheus is at `http://127.0.0.1:9090`. Keep these bound to localhost.

For details about the full pipeline and optional manual steps, see [docs/LIVE_DEMO_RUNBOOK.md](docs/LIVE_DEMO_RUNBOOK.md).

## Pipeline details and examiner guide

See [the Hindi project guide](docs/PROJECT_GUIDE_HI.md) for setup, architecture, component explanations, demo scenarios, and limitations. The project plan is in [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md), and the one-command steps are in [docs/LIVE_DEMO_RUNBOOK.md](docs/LIVE_DEMO_RUNBOOK.md).

GitHub Actions runs verification on hosted Ubuntu runners. The deployment job on `main` requires a private self-hosted runner on the Ubuntu Docker host; configure that runner in the repository before expecting automatic deployment. Pull requests never run on that self-hosted deployment runner.
