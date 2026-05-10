# Infra Alert Analyzer

A lightweight REST API that analyzes Kubernetes and CI/CD infrastructure alerts and returns structured troubleshooting recommendations.

Built with **Python + FastAPI**.

---

## Supported Alert Types

| Alert Type | Description |
|---|---|
| `CrashLoopBackOff` | Pod repeatedly crashing on startup |
| `OOMKilled` | Pod killed due to memory limit exceeded |
| `PendingPod` | Pod stuck in Pending state, cannot be scheduled |
| `ImagePullBackOff` | Pod cannot pull its container image |
| `JenkinsPipelineFailure` | CI/CD pipeline failure |

---

## Project Structure

```
infra-alert-analyzer/
├── app/
│   ├── main.py          # FastAPI app, middleware, exception handlers
│   ├── config.py        # App settings via pydantic-settings
│   ├── models.py        # Request/response Pydantic models
│   ├── analyzer.py      # Core rule-based analysis engine
│   └── routers/
│       ├── analyze.py   # POST /analyze endpoint
│       └── health.py    # GET /health endpoint
├── tests/
│   └── test_api.py      # Unit tests (13 test cases)
├── k8s/
│   ├── deployment.yaml
│   └── service.yaml
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## Local Setup

### Prerequisites

- Python 3.10+
- pip
- Docker
- kind
- kubectl

### Steps

```bash
# 1. Clone the repo
git clone https://github.com/Shrinidhi972004/infra-alert-analyzer.git
cd infra-alert-analyzer

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API live at: `http://localhost:8000`

Interactive Swagger docs at: `http://localhost:8000/docs`

---

## Run Tests

```bash
source venv/bin/activate
pytest tests/ -v
```

Expected output — 13 passed:

```
tests/test_api.py::test_health PASSED
tests/test_api.py::test_crashloop_db_error PASSED
tests/test_api.py::test_crashloop_no_logs PASSED
tests/test_api.py::test_oom_killed PASSED
tests/test_api.py::test_pending_pod_insufficient_resources PASSED
tests/test_api.py::test_pending_pod_pvc PASSED
tests/test_api.py::test_image_pull_unauthorized PASSED
tests/test_api.py::test_image_pull_not_found PASSED
tests/test_api.py::test_jenkins_test_failure PASSED
tests/test_api.py::test_jenkins_timeout PASSED
tests/test_api.py::test_invalid_alert_type PASSED
tests/test_api.py::test_missing_required_fields PASSED
tests/test_api.py::test_empty_pod_name PASSED
13 passed in 0.31s
```

---

## Docker

### Build the image

```bash
docker build -t infra-alert-analyzer:latest .
```

### Run the container locally

```bash
docker run -p 8000:8000 infra-alert-analyzer:latest
```

### Push to Docker Hub

```bash
docker login
docker tag infra-alert-analyzer:latest <your-dockerhub-username>/infra-alert-analyzer:latest
docker push <your-dockerhub-username>/infra-alert-analyzer:latest
```

---

## Deploy to Kubernetes (kind)

### 1. Create a kind cluster

```bash
kind create cluster --name alert-analyzer
```

Or switch context to an existing cluster:

```bash
kubectl config use-context kind-<your-cluster-name>
```

### 2. Create the namespace

```bash
kubectl create namespace alert-analyzer
```

### 3. Apply manifests

```bash
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
```

### 4. Verify the pod is running

```bash
kubectl get pods -n alert-analyzer
```

Expected output:

```
NAME                                    READY   STATUS    RESTARTS   AGE
infra-alert-analyzer-576fcff8d4-f257w   1/1     Running   0          1m
```

### 5. Access the API via port-forward

```bash
kubectl port-forward svc/infra-alert-analyzer 8000:80 -n alert-analyzer
```

API is now accessible at `http://localhost:8000`

---

## API Reference

### `GET /health`

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "ok",
  "version": "1.0.0",
  "app": "Infra Alert Analyzer"
}
```

---

### `POST /analyze`

#### CrashLoopBackOff

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "alert_type": "CrashLoopBackOff",
    "namespace": "aml",
    "pod_name": "nifi-0",
    "logs": "Error: Unable to connect to database",
    "severity": "critical"
  }'
```

```json
{
  "alert_type": "CrashLoopBackOff",
  "namespace": "aml",
  "pod_name": "nifi-0",
  "severity": "critical",
  "summary": "Pod nifi-0 is repeatedly crashing and restarting.",
  "probable_cause": "Application unable to connect to the database on startup.",
  "recommended_steps": [
    "Verify database service is running and reachable from the pod",
    "Check DB_HOST, DB_PORT, DB_USER, DB_PASSWORD environment variables",
    "Inspect Kubernetes secrets and configmaps referenced by the pod",
    "Check network policies blocking egress to the database",
    "Review database logs for refused connections"
  ],
  "commands": [
    "kubectl logs nifi-0 -n aml --previous",
    "kubectl logs nifi-0 -n aml",
    "kubectl describe pod nifi-0 -n aml",
    "kubectl get events -n aml --field-selector involvedObject.name=nifi-0"
  ]
}
```

#### OOMKilled

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "alert_type": "OOMKilled",
    "namespace": "prod",
    "pod_name": "worker-5f4d",
    "logs": "Killed process 1 (java)",
    "severity": "critical"
  }'
```

#### PendingPod

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "alert_type": "PendingPod",
    "namespace": "ml",
    "pod_name": "training-job-0",
    "logs": "0/3 nodes are available: 3 Insufficient cpu",
    "severity": "high"
  }'
```

#### ImagePullBackOff

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "alert_type": "ImagePullBackOff",
    "namespace": "staging",
    "pod_name": "frontend-abc123",
    "logs": "unauthorized: authentication required",
    "severity": "high"
  }'
```

#### JenkinsPipelineFailure

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "alert_type": "JenkinsPipelineFailure",
    "namespace": "ci",
    "pod_name": "my-service",
    "logs": "junit test assertion failed in UserServiceTest",
    "severity": "medium"
  }'
```

---

## Approach

The analyzer uses a rule-based pattern matching engine. Each alert type has a dedicated handler in `app/analyzer.py`. The `logs` field is scanned for keywords to narrow down the probable cause and return context-aware recommendations and kubectl commands.

For example, a `CrashLoopBackOff` alert with logs containing `database` or `connection refused` returns DB-specific steps and env var checks. The same alert type with `permission denied` in logs returns RBAC and securityContext recommendations instead.

Input validation is handled by Pydantic — invalid alert types, missing fields, or empty strings return `422 Unprocessable Entity` automatically.

Request logging middleware tracks method, path, status code, and latency for every request.