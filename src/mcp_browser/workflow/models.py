from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ReplayState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    WAITING_FOR_AGENT = "waiting_for_agent"
    REPAIR_REQUIRED = "repair_required"
    CANCELLED = "cancelled"


@dataclass(slots=True)
class WorkflowStep:
    step_id: str
    tool_name: str
    arguments: dict[str, Any]
    pre_capture: dict[str, Any]
    result: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "tool_name": self.tool_name,
            "arguments": self.arguments,
            "pre_capture": self.pre_capture,
            "result": self.result,
        }


@dataclass(slots=True)
class WorkflowDefinition:
    name: str
    version: int = 1
    failure_mode: str = "stop"
    steps: list[dict[str, Any]] = field(default_factory=list)
    repair_history: list[dict[str, Any]] = field(default_factory=list)
    skill_plan: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "failure_mode": self.failure_mode,
            "steps": self.steps,
            "repair_history": self.repair_history,
            "skill_plan": self.skill_plan,
        }


@dataclass(slots=True)
class WorkflowRecording:
    recording_id: str
    name: str
    steps: list[WorkflowStep] = field(default_factory=list)

    def append(self, step: WorkflowStep) -> None:
        self.steps.append(step)

    def to_definition(self, *, failure_mode: str = "stop") -> WorkflowDefinition:
        return WorkflowDefinition(
            name=self.name,
            failure_mode=failure_mode,
            steps=[step.to_dict() for step in self.steps],
            skill_plan=default_skill_plan(self.name),
        )


@dataclass(slots=True)
class ReplayJob:
    job_id: str
    workflow: WorkflowDefinition
    state: ReplayState = ReplayState.PENDING
    next_step_index: int = 0
    failed_step_index: int | None = None
    error: dict[str, Any] | None = None
    results: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "state": self.state.value,
            "next_step_index": self.next_step_index,
            "failed_step_index": self.failed_step_index,
            "error": self.error,
            "results": self.results,
        }


def default_skill_plan(workflow_name: str) -> dict[str, Any]:
    return {
        "file_name": "SKILL.md",
        "workflow_glob": "*_workflow.yml",
        "instructions": [
            f"Load {workflow_name} workflow YAML.",
            "Run workflow_replay_start with the full workflow fields.",
            "Use workflow_replay_continue only when the job is waiting_for_agent.",
        ],
    }
