# Project Directory Structure

This guide explains the main folders and files in my CI/CD pipeline project. I can use it to describe where each part of the project is kept and what it does.

## Main structure

```text
cicd-pipeline-rollback/
├── .github/workflows/ci.yml
├── master_script.sh
├── deploy/
│   ├── nginx/
│   ├── compose.release.yaml
│   └── prometheus.yml
├── docs/
│   ├── EXAMINER_INTRODUCTION.md
│   ├── LIVE_DEMO_RUNBOOK.md
│   ├── PRESENTATION_SPEAKER_NOTES.md
│   ├── PROJECT_GUIDE_HI.md
│   ├── PROJECT_PLAN.md
│   ├── PROJECT_STRUCTURE.md
│   └── private-materials/ (local reports, slides, and archived evidence; ignored by Git)
├── manager/
├── policy/
├── scripts/
│   ├── build_policy_input.py
│   ├── deploy_release.py
│   ├── source_fingerprint.py
│   └── verify.sh
├── security/
├── tests/
├── app.py
├── compose.yaml
├── Dockerfile
├── Dockerfile.manager
├── requirements.txt
└── README.md
```

## What each part does

| Folder or file | Purpose |
| --- | --- |
| `.github/workflows/ci.yml` | Defines the GitHub Actions workflow. It verifies code and can run the deployment job on a configured self-hosted runner. |
| `app.py` | Contains the small Flask application used to demonstrate releases. It has health, version, and Prometheus metrics endpoints. |
| `Dockerfile` | Builds a container image for the Flask demo application. |
| `compose.yaml` | Runs the demo application locally for a basic check. |
| `deploy/compose.release.yaml` | Defines the release setup, including blue and green application containers, the release manager, Prometheus, and Nginx. |
| `deploy/nginx/` | Holds Nginx configuration. The active upstream file selects which application version receives traffic. |
| `deploy/prometheus.yml` | Configures Prometheus to collect application metrics. |
| `manager/` | Contains the local release manager API and dashboard. It records release information in SQLite using the schema in `schema.sql`. |
| `Dockerfile.manager` | Builds the release manager's container image. |
| `policy/release.rego` | Contains the OPA rules for deciding whether scan and SBOM evidence allow a release. |
| `policy/release_test.rego` | Contains tests for the OPA release policy. |
| `master_script.sh` | Runs the complete local verification, healthy deployment, rollback trial, endpoint checks, and screenshots with one command. |
| `scripts/verify.sh` | Runs the source checks, tests, container build, image scan, SBOM generation, and policy decision. |
| `scripts/deploy_release.py` | Runs the release process, checks the candidate, switches traffic, monitors it, and rolls back when needed. |
| `scripts/build_policy_input.py` | Converts scan and SBOM results into input for the OPA policy. |
| `scripts/source_fingerprint.py` | Creates a fingerprint of project source files for release evidence. |
| `security/semgrep.yml` | Stores the Semgrep rules used during source scanning. |
| `tests/` | Contains automated tests for the demo application and release manager. |
| `requirements.txt` | Lists application and test packages in one file. |
| `README.md` | Gives a short overview and local run instructions. |
| `docs/PROJECT_PLAN.md` | Describes the project goals, design, requirements, and evaluation plan. |
| `docs/PROJECT_GUIDE_HI.md` | Gives a detailed Hindi guide to setup, operation, and demonstration. |
| `docs/EXAMINER_INTRODUCTION.md` | Provides a simple English introduction script for the examiner. |
| `docs/PROJECT_STRUCTURE.md` | Explains the project folders and files. |
| `docs/LIVE_DEMO_RUNBOOK.md` | Gives the one-command demo instructions and optional detailed steps. |
| `docs/PRESENTATION_SPEAKER_NOTES.md` | Contains the simple English speaker script for the presentation. |

## Example explanation for the examiner

“I have kept the project in separate folders so each part is easy to find. The `scripts` folder has the verification and deployment logic. The `policy` folder has the release rules. The `deploy` folder has the Docker Compose, Nginx, and Prometheus configuration. The `manager` folder contains the release history API and dashboard, and the `tests` folder contains automated checks. The GitHub Actions workflow in `.github/workflows` connects these parts and runs the verification process.”

## Local runtime files

Some files are created while running the project, such as scan reports in `artifacts/`, the SQLite database in `manager/instance/`, and deployment state files. They are local runtime data and are ignored by Git, so they are not part of the repository structure shown above.
