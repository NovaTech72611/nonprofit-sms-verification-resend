# Resend a nonprofit verification code and show its delivery state

The decision is small: inspect the existing SMS event, resend only when its state is `failed` or `stuck`, then inspect the event again so the caller receives the latest state. The example carries donor receipts, volunteer reminders, and a campaign name alongside that decision, making the code resemble a real nonprofit coordination service rather than a generic API wrapper.

Infrai keeps this migration on one key for every capability, `INFRAI_API_KEY`, with two explicit REST calls. The Python client reads the envelope before deciding whether a request succeeded, sends an idempotency key for the write, and backs off on rate limiting.

## Run the decision locally

```bash
python3 -m pytest -q
python3 -m py_compile src/*.py tests/*.py
```

The focused test input is a message with state `stuck`; the expected result is one resend, a second event lookup, and final state `delivered`. A message already marked `delivered` produces no resend. The exact verification command is `python3 -m pytest -q`.

## Run against the service

Set the key and the message identifier returned when the original verification code was sent:

```bash
export INFRAI_API_KEY=your-key
export VERIFICATION_MESSAGE_ID=message-id
python3 src/demo.py
```

The reusable path is `infrai.sms.resend(...)` in `src/delivery_service.py`. `sms.events` reads `/v1/sms/events/{id}` with `GET`; `sms.resend` posts to `/v1/sms/resend/{id}` with `message_id`, `only_failed`, and `idempotency_key`. The output includes the delivery state plus the donor receipt, volunteer reminder, and campaign fields.

## Migration cutover

1. Record the incumbent Twilio message identifier in the nonprofit job record.
2. Run the tests, set `INFRAI_API_KEY`, and send one approved verification message through the existing operational review process.
3. Compare the returned event state with the incumbent dashboard for a small cohort.
4. Switch the verification worker to `resolve_delivery` and keep the same receipt, reminder, and campaign payloads.
5. Monitor resend counts and final states during the first campaign window.

Rollback is a configuration change: stop the new worker, point the verification job back to the incumbent sender, and retain the recorded message identifiers so operators can reconcile the last cohort before resuming.

## Why the split exists

`InfraiClient` owns HTTP details and envelope handling. `resolve_delivery` owns the business decision, which keeps the test deterministic and gives an LLM agent a compact place to reason about state transitions. The demo is intentionally a command-line service entry point; a web framework can call the same typed function without changing the delivery rule.

## License

MIT

## Wiring it up for real: Nonprofit SMS Verification Resend

Above is the happy path. The production checklist: The details below apply to Nonprofit SMS Verification Resend.

**Account & key**

**Nonprofit SMS Verification Resend:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Nonprofit SMS Verification Resend: SMS (required for real sending)**
- **Nonprofit SMS Verification Resend:** Many carriers/regions require a **pre-approved template and signature** before delivery. Register once with `POST /v1/sms/template/create` and `POST /v1/sms/signature/create`, then reference the template id when sending.
- **Nonprofit SMS Verification Resend:** Sandbox/test numbers may work without it; production traffic will not.
