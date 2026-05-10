import logging
from app.models import AlertRequest, AnalysisResponse, AlertType

logger = logging.getLogger(__name__)


def analyze_alert(alert: AlertRequest) -> AnalysisResponse:
    logger.info(
        "Analyzing alert | type=%s | pod=%s | namespace=%s | severity=%s",
        alert.alert_type, alert.pod_name, alert.namespace, alert.severity
    )

    handlers = {
        AlertType.CRASH_LOOP_BACK_OFF: _handle_crash_loop,
        AlertType.OOM_KILLED: _handle_oom_killed,
        AlertType.PENDING_POD: _handle_pending_pod,
        AlertType.IMAGE_PULL_BACK_OFF: _handle_image_pull_back_off,
        AlertType.JENKINS_PIPELINE_FAILURE: _handle_jenkins_failure,
    }

    handler = handlers[alert.alert_type]
    result = handler(alert)

    logger.info("Analysis complete | pod=%s | cause=%s", alert.pod_name, result["probable_cause"])
    return AnalysisResponse(
        alert_type=alert.alert_type,
        namespace=alert.namespace,
        pod_name=alert.pod_name,
        severity=alert.severity,
        **result
    )


def _handle_crash_loop(alert: AlertRequest) -> dict:
    logs = (alert.logs or "").lower()

    if "database" in logs or "connection refused" in logs or "connect" in logs:
        probable_cause = "Application unable to connect to the database on startup."
        steps = [
            "Verify database service is running and reachable from the pod",
            "Check DB_HOST, DB_PORT, DB_USER, DB_PASSWORD environment variables",
            "Inspect Kubernetes secrets and configmaps referenced by the pod",
            "Check network policies blocking egress to the database",
            "Review database logs for refused connections",
        ]
    elif "oom" in logs or "killed" in logs or "memory" in logs:
        probable_cause = "Process killed due to memory pressure during startup."
        steps = [
            "Increase memory limits in the pod spec",
            "Check for memory leaks in application startup code",
            "Review resource requests and limits",
        ]
    elif "permission" in logs or "permission denied" in logs:
        probable_cause = "Application lacks required filesystem or secret permissions."
        steps = [
            "Check securityContext and runAsUser settings",
            "Verify mounted secret/configmap permissions",
            "Review RBAC rules for the pod's service account",
        ]
    else:
        probable_cause = "Application is repeatedly failing during startup (exact cause unclear from logs)."
        steps = [
            "Check recent logs for the root error message",
            "Inspect environment variables and mounted secrets",
            "Verify all dependent services are healthy",
            "Check liveness/readiness probe configuration",
            "Review recent deployments or config changes",
        ]

    return {
        "summary": f"Pod {alert.pod_name} is repeatedly crashing and restarting.",
        "probable_cause": probable_cause,
        "recommended_steps": steps,
        "commands": [
            f"kubectl logs {alert.pod_name} -n {alert.namespace} --previous",
            f"kubectl logs {alert.pod_name} -n {alert.namespace}",
            f"kubectl describe pod {alert.pod_name} -n {alert.namespace}",
            f"kubectl get events -n {alert.namespace} --field-selector involvedObject.name={alert.pod_name}",
        ],
    }


def _handle_oom_killed(alert: AlertRequest) -> dict:
    return {
        "summary": f"Pod {alert.pod_name} was killed by the kernel due to out-of-memory (OOMKilled).",
        "probable_cause": "Container exceeded its memory limit. Kubernetes OOM killer terminated the process.",
        "recommended_steps": [
            "Increase the memory limit in the container spec",
            "Set a proper memory request that reflects actual baseline usage",
            "Profile the application for memory leaks",
            "Check if recent code changes introduced higher memory usage",
            "Consider horizontal scaling instead of increasing single pod memory",
        ],
        "commands": [
            f"kubectl describe pod {alert.pod_name} -n {alert.namespace}",
            f"kubectl top pod {alert.pod_name} -n {alert.namespace}",
            f"kubectl get pod {alert.pod_name} -n {alert.namespace} -o jsonpath='{{.spec.containers[*].resources}}'",
            f"kubectl get events -n {alert.namespace} | grep OOMKilled",
        ],
    }


def _handle_pending_pod(alert: AlertRequest) -> dict:
    logs = (alert.logs or "").lower()

    if "insufficient" in logs or "nodes are available" in logs:
        probable_cause = "Cluster has insufficient CPU or memory to schedule the pod."
        steps = [
            "Check node resource availability with kubectl top nodes",
            "Review pod resource requests — they may be too high",
            "Consider scaling up the node group",
            "Check if cluster autoscaler is enabled and functioning",
        ]
    elif "taint" in logs or "toleration" in logs:
        probable_cause = "Pod cannot tolerate node taints — no eligible node found."
        steps = [
            "Review node taints and pod tolerations",
            "Add the required toleration to the pod spec",
            "Check nodeSelector or nodeAffinity rules",
        ]
    elif "pvc" in logs or "volume" in logs or "persistentvolumeclaim" in logs:
        probable_cause = "PersistentVolumeClaim is unbound — pod is waiting for storage."
        steps = [
            "Check PVC status in the namespace",
            "Verify StorageClass exists and has a provisioner",
            "Check available PersistentVolumes",
            "Review storage quota for the namespace",
        ]
    else:
        probable_cause = "Scheduler cannot find a suitable node for the pod."
        steps = [
            "Check node conditions (Ready, MemoryPressure, DiskPressure)",
            "Review pod resource requests and node capacity",
            "Check for node affinity, taints, and tolerations",
            "Verify PVCs are bound if the pod uses persistent storage",
        ]

    return {
        "summary": f"Pod {alert.pod_name} is stuck in Pending state and has not been scheduled.",
        "probable_cause": probable_cause,
        "recommended_steps": steps,
        "commands": [
            f"kubectl describe pod {alert.pod_name} -n {alert.namespace}",
            f"kubectl get nodes -o wide",
            f"kubectl top nodes",
            f"kubectl get pvc -n {alert.namespace}",
            f"kubectl get events -n {alert.namespace} --sort-by='.lastTimestamp'",
        ],
    }


def _handle_image_pull_back_off(alert: AlertRequest) -> dict:
    logs = (alert.logs or "").lower()

    if "unauthorized" in logs or "authentication" in logs or "403" in logs:
        probable_cause = "Registry authentication failed — invalid or missing image pull secret."
        steps = [
            "Verify imagePullSecrets is configured on the pod or service account",
            "Re-create the registry secret with correct credentials",
            "Check secret is in the correct namespace",
            "Confirm registry credentials have not expired",
        ]
    elif "not found" in logs or "404" in logs or "manifest unknown" in logs:
        probable_cause = "Image tag does not exist in the registry."
        steps = [
            "Verify the image name and tag are correct",
            "Check if the image was pushed successfully to the registry",
            "Avoid using 'latest' tag in production — use explicit versioned tags",
            "Review CI/CD pipeline to confirm image push succeeded",
        ]
    else:
        probable_cause = "Kubernetes cannot pull the container image from the registry."
        steps = [
            "Check image name, tag, and registry URL for typos",
            "Verify imagePullSecrets is set if using a private registry",
            "Check network connectivity from nodes to the registry",
            "Inspect registry credentials in the referenced secret",
        ]

    return {
        "summary": f"Pod {alert.pod_name} cannot pull its container image.",
        "probable_cause": probable_cause,
        "recommended_steps": steps,
        "commands": [
            f"kubectl describe pod {alert.pod_name} -n {alert.namespace}",
            f"kubectl get pod {alert.pod_name} -n {alert.namespace} -o jsonpath='{{.spec.containers[*].image}}'",
            f"kubectl get secrets -n {alert.namespace}",
            f"kubectl get serviceaccount -n {alert.namespace} -o yaml",
        ],
    }


def _handle_jenkins_failure(alert: AlertRequest) -> dict:
    logs = (alert.logs or "").lower()

    if "test" in logs or "junit" in logs or "assertion" in logs or "failed" in logs:
        probable_cause = "Pipeline failed due to test failures in the build stage."
        steps = [
            "Review the failed test output in Jenkins console logs",
            "Run tests locally to reproduce the failure",
            "Check if a recent commit broke existing tests",
            "Review SonarQube quality gate results if integrated",
        ]
    elif "docker" in logs or "build" in logs or "dockerfile" in logs:
        probable_cause = "Docker image build failed during the pipeline."
        steps = [
            "Check Dockerfile for syntax errors or invalid instructions",
            "Verify base image is accessible from the Jenkins agent",
            "Check disk space on the Jenkins agent node",
            "Review build args and environment variables passed to Docker",
        ]
    elif "permission" in logs or "access denied" in logs or "credential" in logs:
        probable_cause = "Pipeline failed due to missing credentials or insufficient permissions."
        steps = [
            "Check Jenkins credentials store for expired or missing secrets",
            "Verify the pipeline has access to required credentials by ID",
            "Review IAM roles or service account permissions if deploying to cloud",
        ]
    elif "timeout" in logs or "timed out" in logs:
        probable_cause = "A pipeline stage exceeded its timeout limit."
        steps = [
            "Increase the timeout for the affected stage",
            "Investigate what caused the stage to hang",
            "Check network connectivity from Jenkins agent to external services",
        ]
    else:
        probable_cause = "Jenkins pipeline failed — check console output for the specific error."
        steps = [
            "Review full console output in Jenkins for the root error",
            "Check Jenkinsfile for syntax errors",
            "Verify all required plugins are installed and up to date",
            "Check Jenkins agent health and available resources",
            "Review recent changes to the Jenkinsfile or pipeline config",
        ]

    return {
        "summary": f"Jenkins pipeline for {alert.pod_name} has failed.",
        "probable_cause": probable_cause,
        "recommended_steps": steps,
        "commands": [
            f"# Open Jenkins Blue Ocean for pipeline: {alert.pod_name}",
            f"# Check Jenkins console output at: <jenkins-url>/job/{alert.pod_name}/lastBuild/console",
            f"kubectl get pods -n {alert.namespace} -l app=jenkins",
            f"kubectl logs -n {alert.namespace} -l app=jenkins --tail=100",
        ],
    }