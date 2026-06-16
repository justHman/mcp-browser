from __future__ import annotations

import json
from typing import Any

from mcp_browser.workflow.models import WorkflowDefinition


FULL_FIELD_NAMES = (
    "name",
    "version",
    "failure_mode",
    "steps",
    "repair_history",
    "skill_plan",
)


def workflow_to_yaml(workflow: WorkflowDefinition) -> str:
    """Emit deterministic YAML-compatible text using full field names.

    The Phase 1 contract needs readable YAML fields, but the project does not
    need a runtime YAML dependency yet. JSON is valid YAML 1.2, so this keeps
    the artifact parseable while preserving the required public field names.
    """

    return json.dumps(workflow.to_dict(), indent=2, sort_keys=False)


def workflow_from_payload(payload: dict[str, Any]) -> WorkflowDefinition:
    missing = [name for name in ("name", "steps") if name not in payload]
    if missing:
        raise ValueError(f"Workflow missing required fields: {', '.join(missing)}")
    return WorkflowDefinition(
        name=str(payload["name"]),
        version=int(payload.get("version", 1)),
        failure_mode=str(payload.get("failure_mode", "stop")),
        steps=list(payload["steps"]),
        repair_history=list(payload.get("repair_history", [])),
        skill_plan=dict(payload.get("skill_plan", {})),
    )
