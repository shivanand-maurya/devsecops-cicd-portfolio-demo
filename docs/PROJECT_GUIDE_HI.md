# M.Tech Project Guide: Secure CI/CD with Blue-Green Deployment and Automatic Rollback

**Project title:** Design and Implementation of an Automated CI/CD Pipeline with Containerized Deployment and Rollback
**Implementation:** Flask demo application, Docker Compose, GitHub Actions, Gitleaks, Semgrep, Trivy, SPDX SBOM, OPA, Nginx, Prometheus, SQLite Release Manager.

Yeh guide project ko scratch se setup karne, components samajhne, demo chalane aur examiner ko explain karne ke liye hai. Commands Ubuntu/Linux ke liye hain. Project local/self-hosted academic demo hai; ise internet par expose na karein.

## 1. Examiner ko 30 seconds mein kya bolna hai

“Sir/Ma’am, mera project code se deployment tak release process automate karta hai. Image banne se pehle source code aur secrets scan hote hain, phir tests chalte hain. Docker image ko Trivy scan karta hai, SPDX SBOM banata hai, aur OPA policy decide karti hai ki release allow hai ya block. Allowed release ko blue-green method se deploy karte hain. Nginx traffic naye version par bhejta hai, Prometheus kuch samay tak 5xx error rate aur p95 latency monitor karta hai. Agar degradation lagatar threshold cross kare, controller traffic purane healthy version par switch karke rollback record karta hai. Dashboard par release result dikhta hai.”

## 2. System ka flow

```text
Git push / local run
   -> Gitleaks secret scan + Semgrep source scan
   -> pytest + OPA policy tests
   -> Docker image build
   -> Trivy vulnerability scan + SPDX SBOM
   -> OPA release policy (allow/deny)
   -> Candidate container health/smoke check
   -> Nginx traffic switch (blue <-> green)
   -> Prometheus post-switch error/latency monitoring
   -> Healthy release OR traffic rollback to previous version
   -> Release Manager API + SQLite + dashboard
```

| Component | Is project mein iska kaam |
|---|---|
| Gitleaks | Git working tree mein accidental secrets dhoondhta hai |
| Semgrep | Configured source-code patterns jaise unsafe `eval` aur shell execution dhoondhta hai |
| pytest | Application aur Release Manager behavior check karta hai |
| Trivy | Built image ke OS/Python packages mein vulnerabilities scan karta hai |
| SBOM | Image ke software packages ka SPDX format inventory hai |
| OPA/Rego | Trivy JSON aur SBOM evidence par allow/deny policy lagata hai |
| Docker Compose | App ke blue/green instances, proxy, Prometheus aur manager ko chalata hai |
| Nginx | Active app color ko HTTP traffic forward karta hai |
| Prometheus | App metrics scrape karta hai aur error/latency query deta hai |
| Release Manager | Status aur monitoring/rollback values SQLite mein rakhta hai; dashboard serve karta hai |

Runtime thresholds lab defaults hain: max 5% 5xx, max p95 1000 ms, kam-se-kam 5 requests, do lagatar bad samples. Ye project ke demo ke liye configurable values hain, universal production SLO nahi.

## 3. Scratch se prerequisites install karna

Ubuntu terminal mein:

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip curl ca-certificates
```

Docker Engine aur Compose plugin install karne ke liye Docker ka official Ubuntu guide follow karein: <https://docs.docker.com/engine/install/ubuntu/>. Verify:

```bash
sudo docker run hello-world
docker compose version
```

Agar har Docker command `sudo` maangta hai, `sudo docker` supported mode use karein (commands ke examples mein neeche diya hai), ya apne system par Docker group access configure karke logout/login karein. Docker group root-level privileges deta hai, isliye ise sirf apne trusted machine par use karein.

Project folder mein aayein:

```bash
cd /run/media/shiva/DATA/MTechProjects/cicd-pipeline-rollback
```

Python environment aur dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`requirements.txt` ek hi dependency file hai. Isme app ke packages aur pytest dono hain, isliye Docker images me bhi pytest install hota hai.

## 4. Pehle application aur tests samjho

Unit tests:

```bash
python -m pytest -q
```

Expected: all tests pass. `python -m pytest` use karne se project root Python import path mein rehta hai.

Simple local server (optional):

```bash
python -m app
```

Doosre terminal mein:

```bash
curl http://localhost:5000/health
curl http://localhost:5000/version
curl http://localhost:5000/metrics
```

`Ctrl+C` se local server band karein. Main app endpoints `/`, `/health`, `/version`, `/metrics` hain. `/metrics` Prometheus counters aur request latency histogram deta hai. Health/metrics scrape khud user traffic metrics ko inflate nahi karte.

## 5. Security gates aur image verification chalana

Verification script (source, tests, policy tests, image, Trivy, SBOM, OPA) ek hi command mein:

```bash
bash scripts/verify.sh
```

Agar Docker par sudo required ho:

```bash
DOCKER_CMD="sudo docker" bash scripts/verify.sh
```

Isme internet se scanner images aur base image pehli baar download hongi. Successful run ke baad `artifacts/` mein `trivy.json`, `sbom.spdx.json`, `release-evidence.json`, aur `verification.json` honge. `verification.json` image aur Git commit ko test/scan evidence se bind karta hai; deploy controller matching evidence hi accept karta hai.

Commands ko samajhne ke liye components individually bhi chala sakte hain:

```bash
# Secret scan
sudo docker run --rm -v "$PWD:/src:ro" ghcr.io/gitleaks/gitleaks:latest dir --redact /src

# Configured static analysis
sudo docker run --rm -v "$PWD:/src:ro" semgrep/semgrep:latest semgrep scan --config /src/security/semgrep.yml --error /src

# OPA allow/deny policy tests
sudo docker run --rm -v "$PWD:/work:ro" -w /work openpolicyagent/opa:latest test policy/ -v
```

OPA policy `policy/release.rego` critical CVE aur missing/invalid/incomplete SPDX inventory ko deny karti hai. `policy/release_test.rego` allowed aur denied evidence ke examples test karta hai. Actual Trivy results dependency versions aur scan date ke hisaab se badal sakte hain; report ko dekhein, findings ko chupane ke liye policy disable na karein.

## 6. Blue-green deploy, dashboard aur URLs

Deployment script matching successful verification ke bina proceed nahi karegi. 60-second local monitoring demo:

```bash
python3 scripts/deploy_release.py \
  --image "$(python3 -c 'import json; print(json.load(open("artifacts/verification.json"))["image"])')" \
  --commit "$(git rev-parse HEAD)" \
  --window 60
```

Docker ko sudo chahiye toh:

```bash
DOCKER_CMD="sudo docker" python3 scripts/deploy_release.py \
  --image "$(python3 -c 'import json; print(json.load(open("artifacts/verification.json"))["image"])')" \
  --commit "$(git rev-parse HEAD)" --window 60
```

Service endpoints (sirf local machine par bound):

| URL | Kya dikhata hai |
|---|---|
| `http://127.0.0.1:8081/` | Active application through Nginx |
| `http://127.0.0.1:8081/version` | Is waqt serving app version |
| `http://127.0.0.1:8000/` | Release history dashboard |
| `http://127.0.0.1:8000/api/releases` | Release history JSON API |
| `http://127.0.0.1:9090/` | Prometheus UI |

Live state/checks:

```bash
sudo docker compose --env-file deploy/release.env -f deploy/compose.release.yaml ps
sudo docker compose --env-file deploy/release.env -f deploy/compose.release.yaml logs --tail=50
curl http://127.0.0.1:8081/version
```

`deploy/state.json` active color, image aur version rakhta hai. `deploy/release.env` runtime-generated hai aur Git mein commit nahi hota. Manager database Docker volume mein persist hoti hai.

## 7. Examiner ko automatic rollback dikhana

Pehle ek healthy version deploy hona chahiye taaki previous healthy version available ho. Phir tracked source mein chhota harmless change karke naya commit banayein. Naye commit ka verification dobara chalayein:

```bash
# Example of a harmless tracked change: edit a README line, then
# git add README.md && git commit -m "docs: prepare rollback demonstration"
IMAGE_TAG="managed-app:rollback-$(git rev-parse --short HEAD)" bash scripts/verify.sh
```

Successful scan/build ke baad intentionally degraded candidate ke saath deploy karein:

```bash
CANDIDATE_TEST_MODE=errors DOCKER_CMD="sudo docker" python3 scripts/deploy_release.py \
  --image "managed-app:rollback-$(git rev-parse --short HEAD)" \
  --commit "$(git rev-parse HEAD)" \
  --version-label "rollback-demo-$(date +%s)" \
  --window 30 --interval 5 --min-requests 1
```

Agar Docker sudo ke bina accessible hai, `DOCKER_CMD="sudo docker"` hata dein. App candidate ke `/` requests par HTTP 503 dega; health endpoint pass rahega, isliye candidate switch ke baad monitoring stage tak pahunchta hai. `--min-requests 1` sirf short low-traffic chaos demo ke liye hai; normal observation mein default 5 sample requests rakhein. Do lagatar bad metric samples ke baad controller Nginx ko pichhle color par reload karega. `--version-label` sirf demo ko purane version se visibly alag dikhata hai; deployed image/commit verification se linked rehte hain. Expected process exit code rollback ke liye `2` hai; terminal par rollback message aana expected hai, deployment tooling ise failed release mark karti hai. Verify:

```bash
curl http://127.0.0.1:8081/version
```

Version previous healthy release ka hona chahiye. Dashboard refresh karke `rolled_back`, error rate, p95, duration aur reason dikhayein. Agar rollback test ke liye pehle healthy release nahi hai, do separate releases karein: pehle healthy, phir degraded.

Normal mode wapas: agle deployment mein `CANDIDATE_TEST_MODE` set na karein. Agar current deployment ko stop/clean karna ho:

```bash
sudo docker compose --env-file deploy/release.env -f deploy/compose.release.yaml down
```

Ye manager/Prometheus named volumes preserve karta hai. Data bhi delete karna ho toh `down -v` destructive hai; sirf lab reset ke liye use karein.

## 8. Examiner feedback ke teen improvements ka jawab

1. **Pre-build source/secret gates:** Gitleaks aur Semgrep tests/build se pehle run hote hain. Finding aane par script non-zero exit karti hai; image build stage tak nahi pahunchta.
2. **Post-switch monitoring + delayed rollback:** Initial health check ke baad traffic switch hota hai; Prometheus ke 5xx ratio aur p95 latency ko observation window mein poll karte hain. Sustained threshold breach par old color restore hota hai. Ye feature code mein implemented hai; examiner ko actual pass/fail demo karke hi completed claim karein.
3. **Policy-as-code:** Trivy JSON aur SPDX SBOM ko combined evidence input mein badla jata hai. OPA Rego gate critical vulnerability ya invalid/incomplete SBOM par deny karta hai, aur pipeline image deploy nahi karti.

## 9. GitHub Actions ko automatic banana (optional deployment integration)

`.github/workflows/ci.yml` PR/push par GitHub-hosted Linux runner se verification karata hai. `main` branch push ka deploy job self-hosted runner par chalta hai, kyunki woh tumhare Docker host tak pahunchna chahiye. Iske liye private GitHub repository aur official GitHub self-hosted runner setup zaroori hai: <https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners>.

Runner ko trusted private repo tak limit karein. Public fork pull requests ko self-hosted runner/Docker access na dein. Runner setup na ho toh GitHub deployment job pending rahega; local `scripts/verify.sh` aur `scripts/deploy_release.py` se project phir bhi demo ho sakta hai. Workflow file ka hona apne aap GitHub integration run hone ka proof nahi hai.

## 10. Is workspace par ki gayi verification (8 December 2026)

Yeh numbers isi machine ke local run se hain; inhe performance guarantee ke roop mein present na karein.

- Python automated tests: **8 passed**.
- Gitleaks: **no leaks found**; Semgrep: **0 findings** across 2 configured rules.
- OPA tests: **3/3 passed**; actual image scan and SPDX SBOM gate: **allowed**. SBOM mein 118 packages mile. Trivy report mein **0 Critical**, 59 High, 84 Medium, 90 Low aur 12 Unknown findings the; current requested policy Critical findings ko block karti hai. Report examiner ko khol kar dikhayein, aur High findings ko chhupayein nahi.
- Healthy 60-second observation: **0% 5xx** (21 measured requests), p95 lagbhag **48 ms**.
- Injected degraded candidate: **100% 5xx**, p95 **47.5 ms**; unique release-ID metrics par 2 consecutive bad samples aaye, rollback hua, aur purana `baa081963f06` version active raha.

## 11. Examiner demo checklist

1. `README.md`/architecture flow se problem aur solution 30 sec mein explain.
2. `python -m pytest -q` test output.
3. Verification artifacts: Gitleaks/Semgrep results, Trivy report, SBOM aur OPA decision.
4. Healthy release deploy karke `/version` aur dashboard dikhayein.
5. Degraded candidate inject karke monitoring log aur automatic rollback dikhayein.
6. Dashboard mein new release `rolled_back` status, error ratio, p95 aur rollback reason dikhayein.
7. Claims ko saved output, commit ID aur measured timing ke saath support karein. Demo timings/scan outcomes ko fabricated result ke roop mein report na karein.

## 12. Troubleshooting aur boundaries

| Issue | Check |
|---|---|
| `ModuleNotFoundError` while testing | Project root, active `.venv`, `python -m pytest -q` |
| Docker permission denied | `DOCKER_CMD="sudo docker"` prefix; sudo password prompt expected |
| Docker build/scanner fails | Docker daemon running; internet available; disk space; scanner output |
| Port occupied | `ss -ltnp` and existing containers; manager 8000, Prometheus 9090, proxy 8081 |
| OPA denies release | `artifacts/release-evidence.json`, Trivy report and SBOM inspect; policy intentionally blocks unsafe evidence |
| Deployment refuses evidence | Rerun verify after commit and use exact image tag/commit from `artifacts/verification.json` |
| Candidate never healthy | `docker compose ... ps` and `logs app-blue/app-green`; ensure image built and port/services ready |
| Monitoring gets too few requests | Keep deployment window, synthetic controller requests and Prometheus scrape running; thresholds are demo defaults |
| GitHub deploy pending | Configure private self-hosted runner with matching repository access and labels |

This is an academic single-host demonstration, not production hardened infrastructure: manager API has no authentication; deployment uses local Docker; monitoring thresholds and single-host rollback have limited fault tolerance. Keep services on localhost. Do not put secrets in the repository. Use actual outputs for your report and measured experiments.

## 13. Useful project files

- `app.py`: sample managed service and Prometheus metrics.
- `manager/`: release API, SQLite schema, WSGI entry point and dashboard.
- `security/semgrep.yml`: project static-analysis rules.
- `policy/`: OPA release rules and policy tests.
- `scripts/verify.sh`: end-to-end pre-deployment verification.
- `scripts/build_policy_input.py`: creates OPA input from scan JSON and SBOM.
- `scripts/deploy_release.py`: blue-green switch, monitoring and rollback controller.
- `deploy/compose.release.yaml`: local release platform services.
- `deploy/nginx/`: active upstream configuration.
- `.github/workflows/ci.yml`: hosted CI and optional self-hosted deployment.
