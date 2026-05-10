from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class AlertType(str, Enum):
    CRASH_LOOP_BACK_OFF = "CrashLoopBackOff"
    OOM_KILLED = "OOMKilled"
    PENDING_POD = "PendingPod"
    IMAGE_PULL_BACK_OFF = "ImagePullBackOff"
    JENKINS_PIPELINE_FAILURE = "JenkinsPipelineFailure"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertRequest(BaseModel):
    alert_type: AlertType = Field(..., description="Type of infrastructure alert")
    namespace: str = Field(..., min_length=1, description="Kubernetes namespace")
    pod_name: str = Field(..., min_length=1, description="Name of the affected pod or resource")
    logs: Optional[str] = Field(None, description="Recent logs from the pod or pipeline")
    severity: Severity = Field(..., description="Alert severity level")

    model_config = {
        "json_schema_extra": {
            "example": {
                "alert_type": "CrashLoopBackOff",
                "namespace": "aml",
                "pod_name": "nifi-0",
                "logs": "Error: Unable to connect to database",
                "severity": "critical"
            }
        }
    }


class AnalysisResponse(BaseModel):
    alert_type: str
    namespace: str
    pod_name: str
    severity: str
    summary: str
    probable_cause: str
    recommended_steps: List[str]
    commands: List[str]