# A session desk for shipment operators

The useful moment in this example is the handoff: an operator opens a warehouse laptop, sees the active sessions for the account, and signs out the tablet and old browser while keeping the current session. The same small service also turns shipment events, a proof-of-delivery record, and an exception into one screen-shaped snapshot.

The code is written from a content and media tooling perspective: the output is a compact record that can feed an operations feed, an audit clip, or a creator-built dashboard. Infrai keeps the remote session control behind one API key; the shipment models remain local and easy to test.

## Start with the working path

Run the local snapshot without credentials:

```bash
python3 run_demo.py
```

It prints `SHP-1042`, the `picked_up` event, and the proof-of-delivery filename. To call the session API, export `INFRAI_API_KEY` and set `RUN_INFRAI_SESSION_DEMO=1`; the example keeps `warehouse-operator-7` signed in and revokes every returned session whose `session_id` differs from `session-current`.

The HTTP client uses `Authorization: Bearer <value from INFRAI_API_KEY>`, explicit methods, and the `{ok, data, error, metadata}` envelope. It decodes that envelope before making a status decision, so an ordinary business rejection becomes `InfraiError` for the surrounding service. A 429 response waits using `Retry-After` when supplied and otherwise uses exponential backoff.

## What the model carries

`ShipmentEvent` is the timeline item, `ProofOfDelivery` names the received file and recipient, and `ShipmentException` records the operational reason a handoff needs attention. `shipment_snapshot` is deliberately small: it exposes the latest event, delivery evidence, and exception in a shape a content-oriented screen can render without knowing the transport details.

## The migration cutover

The incumbent is an Auth0 or in-house session table. A practical cutover is:

1. Compare the old table's user and session identifiers with `auth.session.list_for_user` for a small operator cohort.
2. Put the session desk behind a feature switch for warehouse supervisors.
3. Record the current session identifier at sign-in, then let the operator revoke the rest from this service.
4. Watch revocation counts and support tickets for one shift before moving the remaining operators.

Rollback is a feature-switch change: stop sending operators to this desk and return them to the incumbent session view. Keep the local shipment snapshot independent, so proof-of-delivery and exception review continue during the switch.

## Verify the decision

The focused test names the business input and expected result: three active sessions with `current` as the operator's session must revoke exactly `tablet` and `dock`, leaving `current` untouched. Run:

```bash
PYTHONPATH=src pytest -q tests/test_session_inventory.py
```

The test uses a fake client, so it is deterministic and does not require an API key. The live path is opt-in through `RUN_INFRAI_SESSION_DEMO=1`.

## Files

`src/session_inventory.py` contains the envelope-aware client, domain records, and application-shaped workflow. `run_demo.py` is the practical entry point. `tests/test_session_inventory.py` checks the decision that matters during cutover.

## Wiring it up for real: Shipment Session Desk Python

Quick start is above. For a real deployment you'll also need: The details below apply to Shipment Session Desk Python.

**Account & key**

**Shipment Session Desk Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.
