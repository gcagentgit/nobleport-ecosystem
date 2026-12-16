# BD funnel v1 (`core.sales.bd`) — results

**Executed locally on 2026-12-16**, Python 3.11, pydantic 2.9.2, no network, no
CRM writes. Tier: **SIMULATED** for the code. The Dec 15, 2026 BD day summary it
was built from is **REPORTED**: names, meetings and counts are as the rep wrote
them, not checked against the partners.

## Tests

- `core/sales/tests/test_bd.py`: 18 of 18 passed.
- Combined run of `core/sales`, `core/gateway`, `core/registry`: 268 of 268 passed.

## Mutation check: 5 of 5 caught

| injected bug | result |
|---|---|
| a booked meeting implies company info was requested and sent | caught |
| partner email sent instead of parked for approval | caught |
| referral-fee check removed | caught |
| CRM cleanup runs without Michael's approval | caught |
| next BD day ignores the Tuesday/Thursday cadence | caught |

## Output on the Dec 15 register (redacted fixture; real register delivered privately)

| measure | result |
|---|---|
| partners | 20 across 4 lanes (adjusters 5, kitchen/bath vendors 7, restoration 7, supplier 1) |
| meetings booked | 4, plus one call with the time not yet set |
| partner emails drafted | 2 parked for approval (governance gate: PARK); 0 sent |
| follow-ups due Thu Dec 17 | 11 |
| homeowner quotes open | 1 ($7,500), not in HubSpot |
| decisions for Michael | 3 |

Flags raised: one adjuster asked for info but has no email on record (the summary
counts that email as drafted); one adjuster's listed number is dead; a supplier
contact is outside the coverage area; five restoration firms have no town on
record; the CRM board shows 86 cards in "New Lead Inquiry" while the summary text
says 83; the board's dollar totals are placeholders; two printed materials carry
claims (licensed, insured, award) that need evidence on file.

## Defects found and fixed during the build

- The first ladder assumed every partner with a meeting had requested and received
  company info, overstating "info sent" for vendors (4) and restoration (1).
- The homeowner next step said to "reconcile the draft prices" for a single quote
  (`core/sales/funnel.py`).
- A regex lost its leading word boundary to string escaping during a patch; caught
  and repaired before the tests ran.

## Not verified

Partner emails, phone numbers and meeting times; the printed materials' claims;
LeadConnector card counts. HubSpot was checked read-only on 2026-12-16 for the
homeowner and the do-not-pitch address: neither is in HubSpot.
