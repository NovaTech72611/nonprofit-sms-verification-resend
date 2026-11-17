from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable


class InfraiError(RuntimeError):
    """A business response returned by the API envelope."""

    def __init__(self, detail: Any, status: int):
        super().__init__(str(detail))
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class VerificationRequest:
    message_id: str
    donor_receipt: str
    volunteer_reminder: str
    campaign_name: str


@dataclass(frozen=True)
class DeliveryResult:
    message_id: str
    state: str
    resent: bool
    donor_receipt: str
    volunteer_reminder: str
    campaign_name: str


class InfraiClient:
    def __init__(self, key: str | None = None, opener: Callable[..., Any] | None = None):
        self.key = key or os.environ.get("INFRAI_API_KEY")
        if not self.key:
            raise ValueError("INFRAI_API_KEY is required")
        self.opener = opener or urllib.request.urlopen

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"https://api.infrai.cc{path}",
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(3):
            try:
                with self.opener(request) as response:
                    raw = response.read().decode("utf-8")
                    envelope = json.loads(raw)
                    if not envelope.get("ok"):
                        raise InfraiError(envelope.get("error", "request rejected"), response.status)
                    return envelope
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode("utf-8")
                try:
                    envelope = json.loads(raw)
                except json.JSONDecodeError:
                    envelope = {"ok": False, "error": raw}
                if not envelope.get("ok"):
                    if exc.code == 429 and attempt < 2:
                        delay = exc.headers.get("Retry-After")
                        time.sleep(float(delay) if delay else 2**attempt)
                        continue
                    raise InfraiError(envelope.get("error", "request rejected"), exc.code) from exc
                return envelope
        raise InfraiError("request could not be completed", 429)

    def resend(self, message_id: str, request_id: str) -> dict[str, Any]:
        return self._request("POST", f"/v1/sms/resend/{message_id}", {
            "message_id": message_id,
            "only_failed": True,
            "idempotency_key": request_id,
        })

    def events(self, message_id: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/sms/events/{message_id}")


class InfraiSms:
    def __init__(self, client: InfraiClient):
        self._client = client

    def resend(self, message_id: str, request_id: str) -> dict[str, Any]:
        return self._client.resend(message_id, request_id)

    def events(self, message_id: str) -> dict[str, Any]:
        return self._client.events(message_id)


class Infrai:
    def __init__(self, client: InfraiClient):
        self.sms = InfraiSms(client)


def resolve_delivery(request: VerificationRequest, infrai: Infrai, request_id: str) -> DeliveryResult:
    current = infrai.sms.events(request.message_id)
    data = current.get("data", {})
    state = str(data.get("status", data.get("state", "unknown")))
    resent = False
    if state.lower() in {"failed", "stuck"}:
        infrai.sms.resend(request.message_id, request_id)
        resent = True
        refreshed = infrai.sms.events(request.message_id)
        refreshed_data = refreshed.get("data", {})
        state = str(refreshed_data.get("status", refreshed_data.get("state", state)))
    return DeliveryResult(request.message_id, state, resent, request.donor_receipt, request.volunteer_reminder, request.campaign_name)
