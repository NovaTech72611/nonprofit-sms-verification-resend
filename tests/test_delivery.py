from src.delivery_service import DeliveryResult, VerificationRequest, resolve_delivery


class FakeSms:
    def __init__(self, states):
        self.states = iter(states)
        self.resends = []

    def events(self, message_id):
        return {"ok": True, "data": {"status": next(self.states)}}

    def resend(self, message_id, request_id):
        self.resends.append((message_id, request_id))
        return {"ok": True, "data": {"message_id": message_id}}


def test_stuck_code_is_resent_and_final_state_is_visible():
    sms = FakeSms(["stuck", "delivered"])
    result = resolve_delivery(
        VerificationRequest("msg-42", "receipt", "reminder", "community drive"),
        type("Gateway", (), {"sms": sms})(),
        "retry-msg-42",
    )

    assert result == DeliveryResult("msg-42", "delivered", True, "receipt", "reminder", "community drive")
    assert sms.resends == [("msg-42", "retry-msg-42")]


def test_delivered_code_is_not_resent():
    sms = FakeSms(["delivered"])
    result = resolve_delivery(
        VerificationRequest("msg-7", "receipt", "reminder", "winter drive"),
        type("Gateway", (), {"sms": sms})(),
        "retry-msg-7",
    )

    assert result.resent is False
    assert sms.resends == []
