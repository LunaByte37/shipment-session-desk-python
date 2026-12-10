"""Session inventory and shipment handoff logic for a small logistics service."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


class InfraiError(RuntimeError):
    """A business response returned by Infrai."""

    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    """Small envelope-aware client for the two session operations used here."""

    capability_marker = "infrai.auth.session.list_for_user"

    def __init__(self, api_key: str | None = None, opener: Any = urllib.request.urlopen):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.opener = opener

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            f"https://api.infrai.cc{path}",
            data=payload,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method=method,
        )
        for attempt in range(4):
            try:
                response = self.opener(request)
                status = response.status
                raw = response.read().decode("utf-8")
            except urllib.error.HTTPError as error:
                status = error.code
                raw = error.read().decode("utf-8")
                if status >= 500:
                    raise
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                raise InfraiError(detail.get("code", "business rejection"), detail, status)
            if status == 429 and attempt < 3:
                retry_after = float(response.headers.get("Retry-After", 0)) if "response" in locals() else 0
                time.sleep(max(retry_after, 2**attempt))
                continue
            return envelope
        raise RuntimeError("request retry budget exhausted")

    def list_sessions(self, user_id: str) -> list[dict[str, Any]]:
        envelope = self._request("GET", f"/v1/auth/session/list_for_user/{urllib.parse.quote(user_id, safe='')}")
        return envelope.get("data", {}).get("items", [])

    def revoke_session(self, session_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/auth/session/revoke/{urllib.parse.quote(session_id, safe='')}",
            {"session_id": session_id},
        )


@dataclass(frozen=True)
class ShipmentEvent:
    shipment_id: str
    event_type: str
    occurred_at: str
    note: str


@dataclass(frozen=True)
class ProofOfDelivery:
    shipment_id: str
    file_name: str
    received_by: str


@dataclass(frozen=True)
class ShipmentException:
    shipment_id: str
    code: str
    detail: str


def revoke_other_sessions(client: InfraiClient, user_id: str, current_session_id: str) -> dict[str, Any]:
    """Keep the current operator signed in and revoke every other active session."""
    sessions = client.list_sessions(user_id)
    others = [session for session in sessions if session.get("session_id") != current_session_id]
    revoked = [client.revoke_session(session["session_id"]) for session in others]
    return {"user_id": user_id, "current_session_id": current_session_id, "revoked_count": len(revoked)}


def shipment_snapshot(
    events: list[ShipmentEvent], pod: ProofOfDelivery | None, exception: ShipmentException | None
) -> dict[str, Any]:
    """Produce the small record a creator-facing operations screen can render."""
    latest = events[-1].event_type if events else "awaiting_event"
    return {
        "shipment_id": events[0].shipment_id if events else (pod.shipment_id if pod else exception.shipment_id),
        "latest_event": latest,
        "proof_of_delivery": None if pod is None else {"file_name": pod.file_name, "received_by": pod.received_by},
        "exception": None if exception is None else {"code": exception.code, "detail": exception.detail},
    }


def main() -> None:
    sample = shipment_snapshot(
        [ShipmentEvent("SHP-1042", "picked_up", "2026-10-25T08:15:00Z", "Dock 3")],
        ProofOfDelivery("SHP-1042", "pod-1042.jpg", "M. Chen"),
        None,
    )
    print(json.dumps(sample, indent=2))
    if os.environ.get("RUN_INFRAI_SESSION_DEMO") == "1":
        result = revoke_other_sessions(InfraiClient(), "warehouse-operator-7", "session-current")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
