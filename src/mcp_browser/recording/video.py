from __future__ import annotations

import itertools
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp_browser.errors import ErrorCode, McpBrowserError


@dataclass(slots=True)
class VideoRecording:
    recording_id: str
    tab_id: str
    path: Path
    started_at: float
    ffmpeg_path: str
    frame_count: int = 0
    dropped_frames: int = 0
    encoder_closed: bool = False
    stopped_at: float | None = None

    @property
    def state(self) -> str:
        return "stopped" if self.stopped_at is not None else "recording"

    @property
    def duration_s(self) -> float:
        end = self.stopped_at if self.stopped_at is not None else time.monotonic()
        return max(0.0, end - self.started_at)


class VideoRecorder:
    """Phase 1i in-memory contract for CDP screencast plus ffmpeg recording."""

    def __init__(self, *, ffmpeg_path: str | None = "ffmpeg") -> None:
        self.ffmpeg_path = ffmpeg_path
        self._ids = itertools.count(1)
        self._recordings: dict[str, VideoRecording] = {}

    def start(self, *, tab_id: str, output_path: str | Path | None = None) -> dict[str, Any]:
        if not self.ffmpeg_path:
            raise McpBrowserError(
                ErrorCode.TOOL_VALIDATION_FAILED,
                "ffmpeg is not available for video recording",
                hint="Install ffmpeg or configure the recorder ffmpeg_path before starting video.",
                details={"dependency": "ffmpeg", "tool": "record_video_start"},
            )
        recording_id = f"video_{next(self._ids):012x}"
        path = Path(output_path) if output_path else Path("recordings") / f"{recording_id}.mp4"
        recording = VideoRecording(
            recording_id=recording_id,
            tab_id=tab_id,
            path=path,
            started_at=time.monotonic(),
            ffmpeg_path=str(self.ffmpeg_path),
        )
        self._recordings[recording_id] = recording
        return self._payload(recording)

    def stop(self, *, recording_id: str) -> dict[str, Any]:
        recording = self._get(recording_id)
        if recording.stopped_at is None:
            recording.stopped_at = time.monotonic()
            recording.encoder_closed = True
        return self._payload(recording)

    def stop_for_tab(self, tab_id: str) -> list[dict[str, Any]]:
        stopped: list[dict[str, Any]] = []
        for recording in list(self._recordings.values()):
            if recording.tab_id == tab_id and recording.stopped_at is None:
                stopped.append(self.stop(recording_id=recording.recording_id))
        return stopped

    def _get(self, recording_id: str) -> VideoRecording:
        try:
            return self._recordings[recording_id]
        except KeyError as exc:
            raise McpBrowserError(
                ErrorCode.TOOL_VALIDATION_FAILED,
                "Video recording was not found",
                details={"recording_id": recording_id},
            ) from exc

    def _payload(self, recording: VideoRecording) -> dict[str, Any]:
        size_bytes = recording.path.stat().st_size if recording.path.exists() else 0
        return {
            "recording_id": recording.recording_id,
            "tab_id": recording.tab_id,
            "path": str(recording.path),
            "state": recording.state,
            "duration_s": recording.duration_s,
            "size_bytes": size_bytes,
            "frame_count": recording.frame_count,
            "dropped_frames": recording.dropped_frames,
            "encoder_closed": recording.encoder_closed,
            "ffmpeg_path": recording.ffmpeg_path,
        }
