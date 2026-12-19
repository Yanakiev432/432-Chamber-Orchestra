# Patreon membership and archive observations

Private companion to the original campaign worker in integrations/patreon.
No change to the websites, billing, plan, tiers, publication or CRM.
Python standard library. Run tests here with `python3 -B -m unittest -q test_membership.py`.

## Manual operation

- On the approved credential host run `python membership.py --collect /path/to/owner-config` with the existing orchestra configuration. The GET client uses only PATREON_ACCESS_TOKEN. Keep the existing Windows file ACL or use 0600 on POSIX. Do not copy credentials or raw responses between hosts.
- Only a successful complete JSON observation may be passed to the private Fujitsu process. Run `python3 membership.py --ingest ./state` with that single JSON object on stdin. Import exclusively from a trusted source. The allowlist and local checksum do not prove sender identity. No network receiver is provided.
- Run `python3 membership.py --report ./state` for current values, age over 36 hours, prior observation date and count changes. The first delta is unknown. A previous observation need not be yesterday. SQLite uses one last observation per UTC date, private directory and file modes, and rejects older or conflicting input. The table is independent of the original campaign cache. Keep the state directory outside the source checkout.
- There is no scheduled job or OAuth rotation here. On 401 preserve the previous observation. Resolve provisioning on the designated credential host before enabling a scheduler. Never enable concurrent refresh clients.

## Metric definitions and limits

Each published tier is represented by its price in USD cents and member count. Distinct currently entitled tier relationships must reconcile to those counts and the campaign access total. Free includes previous patrons with current free access. A former status alone does not determine access. The historical count includes records without entitlement. Paid tier counts describe access. Trial and gift memberships are flagged separately. The last-charge count covers active, non-gift, non-trial paid-tier records with Paid as their latest charge status, across billing intervals. There is no assumption that these charges fall in the same calendar month.

Entitled and next amounts cover only active non-trial, non-gift paid memberships with a monthly cadence. They are amounts reported by the API in cents. Reconcile earnings and payouts from separate platform exports and bank receipts. No net revenue or conversion claims follow from these counts.

Post counts are for published objects returned by this API, with visibility according to is_public. A restricted post may be available to a subset of members. Playback and tier-specific permissions require separate verification.

Fail closed on unexpected currency or billing terms, conflicting totals, duplicate rows, missing or overlapping tiers, unknown eligibility, unsupported untiered pledges or ambiguous pagination. A changed campaign may require extending the model. Credentials, member identifiers, post text and individual payments never enter the database. Provider reference at https://docs.patreon.com/
