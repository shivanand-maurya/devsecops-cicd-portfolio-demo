# Live Demo Video: Secure CI/CD Portfolio

## Before recording

1. Start Docker Desktop and wait until it says **Running**.
2. Open a terminal in this project folder:

   ```bash
   cd /home/shiva/MTechProjects/cicd-pipeline-rollback
   docker context use desktop-linux
   docker context show
   ```

3. Start screen recording with the terminal visible. Keep the recording continuous while the script runs.

## Run the complete demo

```bash
bash master_script.sh
```

The script runs the security scans, tests, policy checks, image scan and SBOM generation. It then deploys a healthy release, measures it, injects HTTP 503 errors, and demonstrates automatic rollback. Let it finish; the full run takes a few minutes.

## What to show

1. In the terminal, show the passing scan and test results.
2. Open Docker Desktop and show the `release-platform` containers running.
3. Open the portfolio page: <http://127.0.0.1:8081/>
4. Open the release history: <http://127.0.0.1:8000/>
5. Open Prometheus targets: <http://127.0.0.1:9090/graph?g0.expr=up>
6. Return to the terminal and show the healthy metrics, `Rollback complete`, and final `rolled_back` status.

The script saves logs and screenshots under `artifacts/examiner-demo/<run-time>/`.

## Short speaking script

“This is my Secure CI/CD project. I made this portfolio page part of the application so the deployed service looks like a real application. First, the script checks the code and Docker image, runs tests, and checks release policies. Then it deploys the new version and monitors requests with Prometheus. I now simulate HTTP 503 errors. When the error rate crosses the limit, the release manager automatically rolls back to the previous healthy version. The final status and evidence are saved by the script.”

## Recording notes

- Keep the terminal text and browser pages readable; avoid showing unrelated desktop windows.
- If the script stops because a port is already in use, close the old demo stack in Docker Desktop and run the command again.
- The self-hosted GitHub Actions runner is a separate setup. This recording demonstrates the local end-to-end pipeline on Docker Desktop.
