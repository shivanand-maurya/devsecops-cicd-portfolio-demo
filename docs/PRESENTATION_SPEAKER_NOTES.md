# Presentation Speaker Notes

This is a simple English script for the 11 slides in `docs/private-materials/Secure_CICD_Automated_Rollback_Presentation.pptx`. I can speak naturally and use these notes as a guide instead of reading every word.

## Slide 1 — Secure and Resilient CI/CD Pipeline

Good morning. My project is about a secure and resilient CI/CD pipeline. I have designed a workflow that checks a software change, builds an application image, deploys it safely, watches its behavior, and can roll back if the new release has a problem. In this presentation, I will explain the problem, my design, the tools, and the planned evaluation.

## Slide 2 — Why does a release need a safety net?

A change may work on a developer's computer but fail after deployment. When checks are separate and manual, delivery takes longer and it is easier to miss a security or runtime problem. If a bad release reaches users, recovery can also take time. My project idea is to put verification, deployment, monitoring, and recovery into one self-hosted workflow.

## Slide 3 — Project objectives

I have four main objectives. First, verify the source, tests, and image before deployment. Second, connect release evidence to the source commit and keep an SPDX software inventory. Third, start the new version beside the current version and switch traffic only after health checks pass. Finally, monitor the new version and return to the previous one if errors or latency stay above the configured limits. The current target is one trusted repository and one operator-controlled Linux and Docker host.

## Slide 4 — Functional architecture

This slide shows the release flow. Code starts in the GitHub repository. Gitleaks, Semgrep, and pytest check the source and application. Docker builds the image, and Trivy scans it. The pipeline also creates an SPDX SBOM. OPA uses Rego rules to make the release decision. If the release passes, the candidate starts and is checked before Nginx switches traffic. Prometheus observes the running version, and the Flask release manager stores the result in SQLite. A failed check blocks the release or sends traffic back to the last healthy version.

## Slide 5 — DevSecOps controls

I use security and quality checks at different stages. Gitleaks looks for secrets that might have been committed. Semgrep checks source code against configured security rules. pytest checks application behavior, and OPA tests check the release policy. Trivy scans the built image for known vulnerabilities. The SPDX SBOM records the software components. OPA then applies the release rules to the collected evidence. This gives the release a traceable decision before deployment.

## Slide 6 — Blue-green deployment

In blue-green deployment, blue is the current healthy version and green is the new candidate. I start green while blue is still available. After the candidate passes health and smoke checks, Nginx changes the active route to green. This gives me a previous version to return to if the new one has problems during monitoring.

## Slide 7 — Controlled rollback scenario

Here is the example I use to explain rollback. Blue is serving requests. Green is deployed and passes its initial health checks, so Nginx sends traffic to green. If green keeps returning HTTP 5xx errors or its response time stays too high, Prometheus provides the measurements. After the configured consecutive bad samples, the deployment controller switches traffic back to blue and records the reason and metrics in the release manager. The thresholds shown here are settings for this lab demonstration; they are not universal service targets.

## Slide 8 — Implementation stack

Python and Flask provide the demo application and the release manager. pytest checks application and manager behavior. GitHub Actions runs the verification workflow. Gitleaks and Semgrep check source code. Docker packages the application, while Trivy scans the image. SPDX records the components, and OPA with Rego decides whether the evidence meets the policy. Docker Compose runs the local services, Nginx routes traffic between blue and green, Prometheus collects runtime metrics, and SQLite stores release history.

## Slide 9 — Mid-semester progress

This slide shows the status reported at the mid-semester stage. The requirements and architecture were prepared. The Flask application, release manager, verification and policy workflow, and blue-green monitoring flow were still in progress. Tests, scans, deployment trials, and measurements were pending, along with runner setup and final analysis. I will report measured results only after those evaluation steps have been completed.

## Slide 10 — Scope and next steps

The current scope is one trusted repository, one Linux host, Docker Compose, and a local operator workflow. Multi-tenant hosting, Kubernetes, public SaaS, and production high availability are outside this project's current scope. My next steps are to finish integration, run healthy and controlled-failure trials, measure rollback time and policy behavior, check that releases can be traced to commits and SBOMs, and then document the results and hardening work.

## Slide 11 — Conclusion

To conclude, my project brings security checks, controlled deployment, runtime monitoring, and rollback into one self-hosted demonstration. The goal is to make releases easier to verify and recover. Thank you for listening. I am ready to answer your questions.
