# Examiner Introduction Script

## Introduction

Good morning. My project is called **Design and Implementation of a Self-Hosted CI/CD and Release Management Platform with Security Gates and Automated Rollback**.

I have created a system that helps check, deploy, monitor, and recover a small application. The demo application is written in Python with Flask. The pipeline checks a code change before it builds and deploys a Docker image. If the new version passes its checks, it becomes active. If it causes problems after deployment, the system can return traffic to the previous healthy version.

## How I got the idea

The idea came from a common software problem: a code change can work on a developer's computer but fail after deployment. A failed release can also expose a security issue or make the application unavailable. Checking every step by hand takes time, and recovery may be slow.

I wanted to bring these steps into one small project. My goal was to automate the checks, make the deployment process easy to follow, and demonstrate how an application can recover from a bad release. I designed it for a trusted project on a Linux machine, so it can be demonstrated without a paid cloud platform.

## How the project works

When code is pushed to GitHub, GitHub Actions starts the verification workflow. The workflow checks the source code, runs tests, builds a container image, scans the image, creates a software inventory, and asks a policy to decide whether the release can continue.

For an approved release, Docker Compose starts the candidate application beside the current one. Nginx sends traffic to the candidate after its health checks pass. Prometheus then watches the application for errors and slow responses. If the candidate keeps returning errors or becomes too slow during the observation period, the deployment script switches Nginx back to the previous healthy version. The local release manager stores release details and shows them on a dashboard.

## Tools and why I used them

| Tool or technology | Why I used it |
| --- | --- |
| **Python and Flask** | I used Python for the application and deployment logic. Flask provides the small demo application and the local release manager API and dashboard. |
| **pytest** | I used it to check that application endpoints and release manager behavior work as expected before deployment. |
| **GitHub Actions** | I used it to run the verification workflow automatically when code is pushed or a pull request is opened. |
| **Gitleaks** | I used it to look for accidentally committed passwords, tokens, or other secrets in the source. |
| **Semgrep** | I used it to check source code for configured security issues before building the image. |
| **Docker and Docker Compose** | I used Docker to package the application into a repeatable image. Compose runs the application, proxy, monitoring service, and manager together on one host. |
| **Trivy** | I used it to scan the built image for known vulnerabilities. |
| **SPDX SBOM** | I generate a software bill of materials so the release has a record of the components included in the image. |
| **OPA and Rego** | I used a version-controlled policy to decide whether scan results and SBOM information meet the release rules. |
| **Nginx** | I used it as a reverse proxy to direct requests to either the blue or green application version. This enables traffic switching during deployment and rollback. |
| **Prometheus** | I used it to collect application request and duration metrics, then check error rate and response latency after switching traffic. |
| **SQLite** | I used it to store local release history, including release status and deployment results. |

## Example I can explain

For example, imagine that the blue version is currently serving users. The pipeline builds and checks a new green version. If its image passes the security policy and its health check succeeds, Nginx sends traffic to green. During the monitoring period, suppose the green version repeatedly returns HTTP 503 errors. Prometheus metrics show the increased error rate. The deployment script detects that the problem has continued beyond the configured threshold, switches Nginx back to blue, and records the rollback in the release history.

This is a controlled demonstration. I can set the candidate to return errors so I can show the rollback behavior without relying on a real production failure.

## Closing

This project brings together automated testing, security checks, container deployment, monitoring, and rollback in one self-hosted demonstration. It helps make a release process more repeatable and makes recovery from a failed release easier to demonstrate. The current version is an academic prototype for a trusted single-host setup, not a production-ready multi-user platform.

Thank you. I am happy to explain any part of the project.
