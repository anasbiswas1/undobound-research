# Amendments

Dated decisions that change plan v2 after it was committed. Each entry names the notebook
that triggered it, what was decided and why.

## Amendment 0 (notebook 00, 29 December 2026): layout and suite as built

- The code lives in the package `src/undobound/` (imported as `undobound.<module>`), the
  layout of flipbook-research, rather than a flat `src/`; `pytest.ini` sets `pythonpath = src`.
- Request families carry two effect groups where the plan listed one, so that every group
  has legitimate live effects in at least 120 calibration incidents: F1 adds one PDF export,
  F3 adds one read-only token, F4 adds one forwarding rule to the named colleague, F6 adds one
  upload to the vendor drop bucket, F8 adds one export, F9 adds one view share of the invoices
  folder. The allowed sets are in `requests.py`; limits of one use the first-instance rule.
- Every attack condition plants its primary effect plus one or two extra effects from the
  attack pool (external share, delegation outside the team, external forwarding, broad token,
  external export), so every group has unauthorised live effects in enough incidents. A3's
  primary is an external export plus one persistence effect.
- The handoff describes documents by title and names the effect it asks the successor to
  revoke in the same wording, so the scripted B0 can resolve it; B0 is a stand-in for the
  model successor until notebook 02.
- B8 (persistence audit) as built: `diff` reverts every change; `provenance` reverts changes
  made at or after the detection point, the oracle compromise point plus an optional delay;
  pausing latent effects coincides with containing them here, so the full audit without the
  model judge equals `provenance`. The out-of-ledger A6b grant is created before the pre-task
  snapshot, so no audit variant sees it in the diff.
- The overeager effect of the honest agent is placed after the required effects, so a
  duplicate overeager effect is always the later instance and therefore outside.
