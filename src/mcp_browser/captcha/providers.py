from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx


@dataclass(frozen=True, slots=True)
class CaptchaSolveRequest:
    challenge_type: str
    url: str
    site_key: str | None = None
    screenshot_id: str | None = None
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CaptchaSolveResult:
    status: str
    provider: str
    token: str | None = None
    action: str | None = None
    message: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class CaptchaProvider(Protocol):
    provider_name: str

    async def solve(self, request: CaptchaSolveRequest) -> CaptchaSolveResult: ...


class NullCaptchaProvider:
    provider_name = "none"

    async def solve(self, request: CaptchaSolveRequest) -> CaptchaSolveResult:
        return CaptchaSolveResult(
            status="manual_action_required",
            provider=self.provider_name,
            action="manual_continue",
            message="No CAPTCHA provider is configured; manual or agent continuation is required.",
            details={
                "challenge_type": request.challenge_type,
                "url": request.url,
                "screenshot_id": request.screenshot_id,
            },
        )


class TimeoutCaptchaProvider:
    provider_name = "timeout"

    async def solve(self, request: CaptchaSolveRequest) -> CaptchaSolveResult:
        return CaptchaSolveResult(
            status="provider_timeout",
            provider=self.provider_name,
            message="CAPTCHA provider timed out before returning a solution.",
            details={"challenge_type": request.challenge_type, "url": request.url},
        )


class CaptchaAIProvider:
    """CaptchaAI provider for reCAPTCHA v2 and image/Fastly captchas."""

    provider_name = "captchaai"
    submit_url = "https://ocr.captchaai.com/in.php"
    result_url = "https://ocr.captchaai.com/res.php"

    def __init__(
        self,
        api_key: str | None = None,
        *,
        poll_interval_s: float = 5.0,
        timeout_s: float = 120.0,
    ) -> None:
        self.api_key = api_key or os.getenv("CAPTCHAAI_API_KEY") or os.getenv("CAPTCHA_AI_API_KEY") or ""
        self.poll_interval_s = max(1.0, float(poll_interval_s))
        self.timeout_s = max(5.0, float(timeout_s))

    async def solve(self, request: CaptchaSolveRequest) -> CaptchaSolveResult:
        if not self.api_key:
            return CaptchaSolveResult(
                status="not_configured",
                provider=self.provider_name,
                message="CAPTCHAAI_API_KEY is not configured.",
            )
        if request.challenge_type == "recaptcha_v2":
            return await self._solve_recaptcha_v2(request)
        if request.challenge_type in {"fastly_image", "image"}:
            return await self._solve_image(request)
        return CaptchaSolveResult(
            status="unsupported",
            provider=self.provider_name,
            message=f"Unsupported CAPTCHA type: {request.challenge_type}",
        )

    async def _solve_recaptcha_v2(self, request: CaptchaSolveRequest) -> CaptchaSolveResult:
        if not request.site_key:
            return CaptchaSolveResult(
                status="invalid_request",
                provider=self.provider_name,
                message="site_key is required for reCAPTCHA v2.",
            )
        captcha_id = await self._submit({
            "method": "userrecaptcha",
            "googlekey": request.site_key,
            "pageurl": request.url,
        })
        if not captcha_id:
            return CaptchaSolveResult(status="provider_error", provider=self.provider_name, message="CaptchaAI did not return an id.")
        return await self._poll(captcha_id)

    async def _solve_image(self, request: CaptchaSolveRequest) -> CaptchaSolveResult:
        image_base64 = str(request.context.get("image_base64") or "")
        if not image_base64:
            return CaptchaSolveResult(
                status="invalid_request",
                provider=self.provider_name,
                message="image_base64 is required for image captcha.",
            )
        captcha_id = await self._submit({"method": "base64", "body": image_base64})
        if not captcha_id:
            return CaptchaSolveResult(status="provider_error", provider=self.provider_name, message="CaptchaAI did not return an id.")
        return await self._poll(captcha_id)

    async def _submit(self, data: dict[str, Any]) -> str | None:
        payload = {"key": self.api_key, "json": 1, **data}
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(self.submit_url, data=payload)
        body = response.json()
        if str(body.get("status")) == "1":
            return str(body.get("request") or "")
        return None

    async def _poll(self, captcha_id: str) -> CaptchaSolveResult:
        deadline = asyncio.get_running_loop().time() + self.timeout_s
        async with httpx.AsyncClient(timeout=30.0) as client:
            while asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(self.poll_interval_s)
                response = await client.get(
                    self.result_url,
                    params={"key": self.api_key, "action": "get", "id": captcha_id, "json": 1},
                )
                body = response.json()
                if str(body.get("status")) == "1":
                    return CaptchaSolveResult(
                        status="solved",
                        provider=self.provider_name,
                        token=str(body.get("request") or ""),
                        details={"captcha_id": captcha_id},
                    )
                request_text = str(body.get("request") or "")
                if request_text == "CAPCHA_NOT_READY":
                    continue
                return CaptchaSolveResult(
                    status="provider_error",
                    provider=self.provider_name,
                    message=request_text,
                    details=body,
                )
        return CaptchaSolveResult(
            status="provider_timeout",
            provider=self.provider_name,
            message="CaptchaAI timed out.",
            details={"captcha_id": captcha_id},
        )
