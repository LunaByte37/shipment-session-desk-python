from session_inventory import revoke_other_sessions, shipment_snapshot


class FakeClient:
    def __init__(self):
        self.revoked = []

    def list_sessions(self, user_id):
        return [{"session_id": "current"}, {"session_id": "tablet"}, {"session_id": "dock"}]

    def revoke_session(self, session_id):
        self.revoked.append(session_id)
        return {"ok": True}


def test_operator_keeps_current_session_and_signs_out_other_devices():
    client = FakeClient()

    result = revoke_other_sessions(client, "operator-7", "current")

    assert client.revoked == ["tablet", "dock"]
    assert result["revoked_count"] == 2


def test_snapshot_marks_delivery_and_exception_for_operations_view():
    snapshot = shipment_snapshot([], None, type("ExceptionRecord", (), {"shipment_id": "SHP-9", "code": "ADDRESS", "detail": "Gate closed"})())

    assert snapshot == {
        "shipment_id": "SHP-9",
        "latest_event": "awaiting_event",
        "proof_of_delivery": None,
        "exception": {"code": "ADDRESS", "detail": "Gate closed"},
    }
