import json
import os

from delivery_service import Infrai, InfraiClient, VerificationRequest, resolve_delivery


def main() -> None:
    message_id = os.environ.get("VERIFICATION_MESSAGE_ID")
    if not message_id:
        raise SystemExit("VERIFICATION_MESSAGE_ID is required")
    request = VerificationRequest(message_id, "donor receipt ready", "volunteer shift reminder", "spring campaign")
    infrai = Infrai(InfraiClient())
    result = resolve_delivery(request, infrai, request_id=f"nonprofit-{message_id}")
    print(json.dumps(result.__dict__, indent=2))


if __name__ == "__main__":
    main()
