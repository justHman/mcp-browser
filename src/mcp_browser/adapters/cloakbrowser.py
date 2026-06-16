"""CloakBrowser adapter — the only adapter.

Uses ``cloakbrowser.launch_persistent_context_async`` as the primary API
for stealth browser automation with built-in humanize.
"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext, Page

    from mcp_browser.config import AppConfig

log = structlog.get_logger()


class CloakBrowserAdapter:
    """Manages a single CloakBrowser persistent context."""

    def __init__(self) -> None:
        self._context: BrowserContext | None = None
        self._launched = False

    @property
    def context(self) -> BrowserContext:
        if self._context is None:
            raise RuntimeError("Browser not launched — call launch() first")
        return self._context

    @property
    def is_launched(self) -> bool:
        return self._launched

    async def launch(self, config: AppConfig) -> BrowserContext:
        """Launch a CloakBrowser persistent context."""
        from cloakbrowser import launch_persistent_context_async

        profile_dir = Path(config.browser.profile_dir).resolve()
        profile_dir.mkdir(parents=True, exist_ok=True)

        launch_kwargs: dict = {
            "user_data_dir": str(profile_dir),
            "headless": config.browser.headless,
            "humanize": config.browser.humanize,
            "human_preset": config.browser.human_preset,
            "locale": config.browser.locale,
            "timezone": config.browser.timezone,
            "extra_http_headers": {
                "Accept-Language": ",".join(config.browser.languages),
            },
            "viewport": {
                "width": config.browser.viewport_width,
                "height": config.browser.viewport_height,
            },
        }

        # NOTE: debug_cursor is handled by PlaywrightRuntime, not CloakBrowser

        if config.recording.video_enabled:
            video_dir = Path(config.recording.video_dir).resolve()
            video_dir.mkdir(parents=True, exist_ok=True)
            launch_kwargs["record_video_dir"] = str(video_dir)

        if config.recording.har_enabled:
            har_dir = Path(config.recording.har_dir).resolve()
            har_dir.mkdir(parents=True, exist_ok=True)
            launch_kwargs["record_har_path"] = str(har_dir / "trace.har")

        log.info(
            "launching_cloakbrowser",
            profile=str(profile_dir),
            headless=config.browser.headless,
            humanize=config.browser.humanize,
        )

        self._context = await launch_persistent_context_async(**launch_kwargs)
        self._launched = True
        log.info("cloakbrowser_launched", pages=len(self._context.pages))
        return self._context

    async def close(self) -> dict:
        """Close context, finalize video if recorded."""
        result: dict = {"closed": True}
        if self._context is None:
            return result

        # Collect video paths before close
        video_paths: list[str] = []
        for page in self._context.pages:
            try:
                if page.video:
                    path = await page.video.path()
                    video_paths.append(str(path))
            except Exception:
                pass

        await self._context.close()
        self._context = None
        self._launched = False

        # Finalize videos with ffmpeg if available
        finalized = []
        if video_paths and shutil.which("ffmpeg"):
            for vp in video_paths:
                try:
                    final = await _finalize_webm(vp)
                    if final:
                        finalized.append(final)
                except Exception as exc:
                    log.warning("video_finalize_failed", path=vp, error=str(exc))

        if finalized:
            result["videos"] = finalized

        log.info("cloakbrowser_closed", videos=len(finalized))
        return result

    def get_page(self, tab_id: int = 0) -> Page:
        """Get page by tab index."""
        pages = self.context.pages
        if tab_id < 0 or tab_id >= len(pages):
            raise IndexError(f"Tab {tab_id} not found, have {len(pages)} tabs")
        return pages[tab_id]


async def _finalize_webm(raw_path: str) -> str | None:
    """Use ffmpeg to finalize a raw WebM recording."""
    src = Path(raw_path)
    if not src.exists():
        return None
    dst = src.with_suffix(".final.webm")
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-i", str(src), "-c", "copy", str(dst),
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()
    if proc.returncode == 0 and dst.exists():
        src.unlink(missing_ok=True)
        final = dst.with_suffix("").with_suffix(".webm")
        dst.rename(final)
        return str(final)
    return str(src)
