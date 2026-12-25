# Project Plan: Self-Hosted CI/CD and Release Management Platform

## Purpose

Build a self-hosted tool that helps a developer deploy and recover their own containerized application on a Linux machine. The project will automate release checks, deployment, health verification, and rollback. It is intended to be useful for personal or small-team projects without requiring a paid cloud server.

## Working title

**Design and Implementation of a Self-Hosted CI/CD and Release Management Platform with Security Gates and Automated Rollback**

## Intended user and use case

A developer has a trusted application repository and a Linux machine on which that application should run. A code change triggers an automated workflow. The workflow tests the change, builds and scans an immutable container image, and deploys a candidate release. The previous healthy release remains available until the candidate passes its checks. If verification fails, the system restores or keeps the previous release and records what happened.

## Minimum usable product (MVP)

1. **Project configuration:** a version-controlled manifest identifies the trusted application repository, image name, health endpoint, and deployment settings.
2. **Pre-build source security:** Gitleaks checks for secrets and Semgrep checks source code before image build; configured findings fail the job.
3. **CI workflow:** GitHub Actions runs application tests, builds an image tagged by commit, scans the image, and produces an SBOM artifact.
4. **Local release agent:** a controlled Linux machine receives the approved release and runs the deployment workflow using Docker Compose.
5. **OPA policy gate:** OPA/Rego denies deployment if Trivy reports a critical vulnerability or the SBOM is missing, invalid, or missing required metadata.
6. **Blue-green deployment:** the candidate starts beside the current release; a reverse proxy routes traffic only after health and smoke checks pass.
7. **Post-switch monitoring:** Prometheus measures 5xx error rate and request latency during a configurable observation window; sustained degradation triggers delayed rollback.
8. **Automatic rollback:** failed candidate checks or post-switch degradation return traffic to the last healthy release.
9. **Release history:** the system records commit, image tag, security decisions, runtime metrics, deployment status, and rollback timing.
10. **Operator interface:** a small local dashboard displays application status, recent releases, monitoring outcomes, and deployment logs.

## Architecture (initial proposal)

```text
Trusted Git repository
        |
        v
GitHub Actions: Gitleaks + Semgrep -> tests -> image build -> Trivy + SBOM -> OPA decision
        |
        v
Local release agent / deployment host
        |
        +--> Candidate container (blue or green)
        |         |
        |         +--> health and smoke checks
        |
        +--> Nginx switches traffic after successful checks
        |         |
        |         +--> Prometheus observes errors/latency for a fixed window
        |                    |
        |                    +--> sustained degradation: route back to last healthy release
        |
        +--> SQLite release history + local dashboard/logs
```

The first version will support one trusted application repository and one Linux deployment host. Supporting arbitrary public repositories, multi-user tenancy, Kubernetes, and public SaaS hosting is outside the initial scope.

## Functional requirements

- Run tests before a release can be deployed.
- Build an immutable container image tied to a source commit.
- Apply a documented vulnerability policy and retain scan output.
- Generate and retain an SBOM for each release candidate.
- Run secret detection and source-code analysis before image build.
- Evaluate Trivy output and SBOM metadata with a version-controlled OPA/Rego policy.
- Start the candidate without immediately removing the active release.
- Check readiness and expected application behavior before switching traffic.
- Observe live 5xx rate and request latency for a fixed post-switch window.
- Keep or restore the previous healthy release when checks fail.
- Store a searchable local deployment history and relevant logs.
- Allow an operator to request rollback to a selected previous healthy version.

## Non-functional requirements

- Work on a personal Ubuntu/Linux host with Docker Engine and Compose.
- Require no paid cloud service for local use.
- Keep deployment secrets out of Git and out of application logs.
- Limit the first version to trusted repositories and an operator-controlled host.
- Make release outcomes understandable and reproducible.

## Evaluation plan

Compare a manual baseline with the automated workflow across successful deployments and controlled failures. Measure:

- time from release request to healthy active release;
- rollback recovery time after a health-check failure;
- duration of failed health probes during deployment;
- whether tests and security gates block configured failure cases;
- whether every deployed image can be traced to a source commit and SBOM.
- whether source, vulnerability, and SBOM policy gates block controlled failure fixtures;
- whether post-switch monitoring detects a controlled error/latency regression and rolls back.

Run multiple repetitions and report the observed data. Do not claim production deployment or performance results until they have actually been measured.

## Implementation phases

1. Confirm host prerequisites and create a clean project environment.
2. Build the release manager's application and local data model.
3. Define the managed application's container and health checks.
4. Add pre-build Gitleaks and Semgrep source gates.
5. Implement CI tests, image build, Trivy scanning, and SBOM generation.
6. Add OPA/Rego policy tests for critical CVEs and SBOM compliance.
7. Implement blue-green deployment, traffic switching, and initial rollback.
8. Add Prometheus metrics, post-switch observation, and delayed rollback.
9. Add release history and local dashboard.
10. Exercise successful and controlled-failure releases; collect measurements.
11. Update the dissertation outline and write the results from actual runs.

## Security boundaries

- Use a private repository for any self-hosted GitHub runner.
- Only trusted workflow changes may deploy to the local host.
- The deployment host and Docker socket are powerful; do not expose the control interface to the public internet.
- Use synthetic or non-sensitive data in the academic prototype.
- Store tokens and deployment credentials only in approved secret storage; never commit them.

## Initial stack proposal

- Python with Flask for the local operator interface/API.
- SQLite for release metadata and history.
- Docker Engine and Docker Compose for containers and local services.
- GitHub Actions for CI workflow orchestration.
- Nginx for blue-green traffic routing.
- Trivy for image vulnerability scanning; BuildKit SBOM/provenance support where available.
- Semgrep for source-code analysis and Gitleaks for secret detection.
- Open Policy Agent (OPA/Rego) for version-controlled release decisions.
- Prometheus and application metrics for the post-switch observation window.

The stack can be adjusted if a required component is unavailable on the student's host.
