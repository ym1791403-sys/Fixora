# ByteForce — Odoo conversion (no AI strengthening)

Per Youssef's latest instruction, this package converts ByteForce to Odoo **without** strengthening/adding AI. The existing AI Agent stays on the current live site only; no LLM keys or AI code are included here.

## What is built
Installable Odoo 17-style custom module `byteforce/`:
- Models: registered devices, repair guides, maintenance centers/technicians, diagnoses (records + feedback), repair requests (sequence BF-00001, states, appointment, chatter/activities), reviews with computed center rating, request messages.
- Backend: ByteForce menu — Requests, Guides, Centers, Diagnoses.
- Website: `/byteforce` + `/byteforce/guides` (search), `/byteforce/centers` (approved+verified only), `/byteforce/request` (logged-in repair request form).
- Security: portal/public read where appropriate, internal users manage.

## Feature transfer map (current site → Odoo)
| Current ByteForce | Odoo |
|---|---|
| Sign-up / Device Owner / Certified Tech | Odoo users + portal; centers need approval state (pending→approved) |
| Registered devices, dashboard, notifications | `byteforce.device`, portal `/my`, mail.thread/activities |
| Diagnosis form/report/history/feedback | `byteforce.diagnosis` records (form UI to finish in Website builder) |
| Repair guides search/filters | `byteforce.guide` + website search; import MyFixit seed data as CSV |
| Technicians map/filters/cards/reviews | `byteforce.center` + reviews/rating; map needs website JS embed (Leaflet) |
| Request repair / booking / status | `byteforce.repair.request` states + appointment |
| Messages with technician | `byteforce.request.message` / chatter |
| Admin stats/users/centers/requests | Odoo backend views (pivot/graph can be added) |
| Arabic/English | Odoo translations (.po) — to generate after install |
| PDF diagnosis report | Odoo QWeb report — to add |
| Datasets (ORA/MyFixit/Backblaze), ML hard-drive model, USB/Serial diagnosis | **Do not transfer into Odoo** — keep as external service/API or drop; statistics can be imported as static content |
| AI Agent | **Excluded by instruction** (stays on current site) |

## What needs Youssef's Odoo account — critical
- **Odoo Online (SaaS) does NOT allow installing custom modules.** This module needs **Odoo.sh or self-hosted Odoo** (custom addons path), then Apps → Update Apps List → install ByteForce.
- If the competition's "Odoo – Felo Website" is the hosted Website builder only, use it for the public pages (home, guides, centers, request form via Website/Form builder + CRM/Helpdesk app) and present this module as the full-system version; custom code cannot be uploaded to SaaS.
- Data migration still needed: export guides/centers/users from Supabase → import CSV into Odoo models. No credentials are in this package.

## Verify
Python syntax + XML well-formedness checked locally (see report). Full install test requires an Odoo 17 instance — not available on this VM.
