from __future__ import annotations

import itertools
from typing import Any

from mcp_browser.errors import ErrorCode, McpBrowserError
from mcp_browser.workflow.codec import workflow_from_payload, workflow_to_yaml
from mcp_browser.workflow.models import ReplayJob, ReplayState, WorkflowRecording, WorkflowStep


class WorkflowManager:
    def __init__(self) -> None:
        self._recording_ids = itertools.count(1)
        self._step_ids = itertools.count(1)
        self._job_ids = itertools.count(1)
        self.recordings: dict[str, WorkflowRecording] = {}
        self.active_recording_id: str | None = None
        self.jobs: dict[str, ReplayJob] = {}

    def start_recording(self, *, name: str) -> WorkflowRecording:
        recording = WorkflowRecording(
            recording_id=f"rec_{next(self._recording_ids):04x}",
            name=name,
        )
        self.recordings[recording.recording_id] = recording
        self.active_recording_id = recording.recording_id
        return recording

    def stop_recording(self, *, recording_id: str | None = None, failure_mode: str = "stop") -> dict[str, Any]:
        recording = self._get_recording(recording_id or self.active_recording_id)
        if self.active_recording_id == recording.recording_id:
            self.active_recording_id = None
        workflow = recording.to_definition(failure_mode=failure_mode)
        return {
            "recording_id": recording.recording_id,
            "workflow": workflow.to_dict(),
            "yaml": workflow_to_yaml(workflow),
            "step_count": len(workflow.steps),
        }

    def active_recording(self) -> WorkflowRecording | None:
        if self.active_recording_id is None:
            return None
        return self.recordings.get(self.active_recording_id)

    def append_success(
        self,
        *,
        tool_name: str,
        arguments: dict[str, Any],
        pre_capture: dict[str, Any],
        result: dict[str, Any],
    ) -> None:
        recording = self.active_recording()
        if recording is None:
            return
        recording.append(
            WorkflowStep(
                step_id=f"step_{next(self._step_ids):04x}",
                tool_name=tool_name,
                arguments=dict(arguments),
                pre_capture=pre_capture,
                result=result,
            )
        )

    def create_job(self, workflow_payload: dict[str, Any]) -> ReplayJob:
        try:
            workflow = workflow_from_payload(workflow_payload)
        except (TypeError, ValueError) as exc:
            raise McpBrowserError(
                ErrorCode.TOOL_VALIDATION_FAILED,
                "Workflow schema is invalid",
                details={"error": str(exc)},
            ) from exc
        job = ReplayJob(job_id=f"wfjob_{next(self._job_ids):04x}", workflow=workflow)
        self.jobs[job.job_id] = job
        return job

    def get_job(self, job_id: str) -> ReplayJob:
        try:
            return self.jobs[job_id]
        except KeyError as exc:
            raise McpBrowserError(
                ErrorCode.SES_NOT_FOUND,
                "Workflow replay job not found",
                details={"job_id": job_id},
            ) from exc

    def cancel_job(self, job_id: str) -> ReplayJob:
        job = self.get_job(job_id)
        job.state = ReplayState.CANCELLED
        return job

    def apply_patch(
        self,
        workflow_payload: dict[str, Any],
        *,
        patch: dict[str, Any],
        reason: str,
    ) -> dict[str, Any]:
        workflow = workflow_from_payload(workflow_payload)
        if "steps" not in patch:
            raise McpBrowserError(
                ErrorCode.TOOL_VALIDATION_FAILED,
                "Workflow patch must include full 'steps' field",
            )
        workflow.steps = list(patch["steps"])
        workflow.version += 1
        workflow.repair_history.append({"reason": reason, "version": workflow.version})
        return {"workflow": workflow.to_dict(), "yaml": workflow_to_yaml(workflow)}

    def _get_recording(self, recording_id: str | None) -> WorkflowRecording:
        if recording_id is None:
            raise McpBrowserError(
                ErrorCode.SES_NOT_FOUND,
                "No workflow recording is active",
            )
        try:
            return self.recordings[recording_id]
        except KeyError as exc:
            raise McpBrowserError(
                ErrorCode.SES_NOT_FOUND,
                "Workflow recording not found",
                details={"recording_id": recording_id},
            ) from exc
