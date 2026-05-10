import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


# ── Health ──────────────────────────────────────────────────────────────────

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ── CrashLoopBackOff ─────────────────────────────────────────────────────────

def test_crashloop_db_error():
    r = client.post("/analyze", json={
        "alert_type": "CrashLoopBackOff",
        "namespace": "aml",
        "pod_name": "nifi-0",
        "logs": "Error: Unable to connect to database",
        "severity": "critical"
    })
    assert r.status_code == 200
    data = r.json()
    assert data["alert_type"] == "CrashLoopBackOff"
    assert "database" in data["probable_cause"].lower()
    assert len(data["recommended_steps"]) > 0
    assert any("nifi-0" in cmd for cmd in data["commands"])


def test_crashloop_no_logs():
    r = client.post("/analyze", json={
        "alert_type": "CrashLoopBackOff",
        "namespace": "default",
        "pod_name": "api-server-7d9f",
        "logs": None,
        "severity": "high"
    })
    assert r.status_code == 200
    assert len(r.json()["recommended_steps"]) > 0


# ── OOMKilled ────────────────────────────────────────────────────────────────

def test_oom_killed():
    r = client.post("/analyze", json={
        "alert_type": "OOMKilled",
        "namespace": "prod",
        "pod_name": "worker-5f4d",
        "logs": "Killed process 1 (java)",
        "severity": "critical"
    })
    assert r.status_code == 200
    data = r.json()
    assert "memory" in data["probable_cause"].lower()
    assert any("memory" in step.lower() for step in data["recommended_steps"])


# ── PendingPod ───────────────────────────────────────────────────────────────

def test_pending_pod_insufficient_resources():
    r = client.post("/analyze", json={
        "alert_type": "PendingPod",
        "namespace": "ml",
        "pod_name": "training-job-0",
        "logs": "0/3 nodes are available: 3 Insufficient cpu",
        "severity": "high"
    })
    assert r.status_code == 200
    data = r.json()
    assert "insufficient" in data["probable_cause"].lower() or "cpu" in data["probable_cause"].lower() or "memory" in data["probable_cause"].lower()


def test_pending_pod_pvc():
    r = client.post("/analyze", json={
        "alert_type": "PendingPod",
        "namespace": "storage",
        "pod_name": "db-0",
        "logs": "persistentvolumeclaim not found",
        "severity": "medium"
    })
    assert r.status_code == 200
    data = r.json()
    assert any("pvc" in step.lower() or "storage" in step.lower() or "volume" in step.lower()
               for step in data["recommended_steps"])


# ── ImagePullBackOff ─────────────────────────────────────────────────────────

def test_image_pull_unauthorized():
    r = client.post("/analyze", json={
        "alert_type": "ImagePullBackOff",
        "namespace": "staging",
        "pod_name": "frontend-abc123",
        "logs": "unauthorized: authentication required",
        "severity": "high"
    })
    assert r.status_code == 200
    data = r.json()
    assert "authentication" in data["probable_cause"].lower() or "secret" in data["probable_cause"].lower()


def test_image_pull_not_found():
    r = client.post("/analyze", json={
        "alert_type": "ImagePullBackOff",
        "namespace": "prod",
        "pod_name": "backend-xyz",
        "logs": "manifest unknown: manifest not found",
        "severity": "critical"
    })
    assert r.status_code == 200
    data = r.json()
    assert "tag" in data["probable_cause"].lower() or "exist" in data["probable_cause"].lower()


# ── JenkinsPipelineFailure ───────────────────────────────────────────────────

def test_jenkins_test_failure():
    r = client.post("/analyze", json={
        "alert_type": "JenkinsPipelineFailure",
        "namespace": "ci",
        "pod_name": "my-service",
        "logs": "junit test assertion failed in UserServiceTest",
        "severity": "medium"
    })
    assert r.status_code == 200
    data = r.json()
    assert "test" in data["probable_cause"].lower()


def test_jenkins_timeout():
    r = client.post("/analyze", json={
        "alert_type": "JenkinsPipelineFailure",
        "namespace": "ci",
        "pod_name": "deploy-pipeline",
        "logs": "stage timed out after 10 minutes",
        "severity": "high"
    })
    assert r.status_code == 200
    data = r.json()
    assert "timeout" in data["probable_cause"].lower()


# ── Validation errors ────────────────────────────────────────────────────────

def test_invalid_alert_type():
    r = client.post("/analyze", json={
        "alert_type": "SomeRandomAlert",
        "namespace": "default",
        "pod_name": "pod-1",
        "severity": "low"
    })
    assert r.status_code == 422


def test_missing_required_fields():
    r = client.post("/analyze", json={"alert_type": "OOMKilled"})
    assert r.status_code == 422


def test_empty_pod_name():
    r = client.post("/analyze", json={
        "alert_type": "OOMKilled",
        "namespace": "default",
        "pod_name": "",
        "severity": "low"
    })
    assert r.status_code == 422