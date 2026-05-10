import logging
from fastapi import APIRouter, HTTPException
from app.models import AlertRequest, AnalysisResponse
from app.analyzer import analyze_alert

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/analyze", response_model=AnalysisResponse, summary="Analyze an infrastructure alert")
def analyze(alert: AlertRequest):
    """
    Accepts an infrastructure alert payload and returns structured
    troubleshooting recommendations.

    Supported alert types:
    - **CrashLoopBackOff** — pod repeatedly crashing on startup
    - **OOMKilled** — pod killed due to memory limit exceeded
    - **PendingPod** — pod stuck in Pending, cannot be scheduled
    - **ImagePullBackOff** — pod cannot pull its container image
    - **JenkinsPipelineFailure** — CI/CD pipeline failure
    """
    try:
        return analyze_alert(alert)
    except Exception as e:
        logger.exception("Unexpected error during analysis: %s", str(e))
        raise HTTPException(status_code=500, detail="Internal server error during analysis.")