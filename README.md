# Alma Mingle backend

Django API for the campus room. The only public API is `/api/room/`. The old Flirts routes for swipes, coins, themes, galleries, study sessions, notifications, and the websocket chat are no longer mounted. The old Flirts packages are still on disk so nothing already stored is thrown away, but Django does not load them.

Paystack charges Alma Plus at GHS 29 (2900 pesewas) and Alma Premium at GHS 59 (5900 pesewas). A plan turns on only after a signed `charge.success` webhook. A repeated webhook does not add a second month.

## Room API

All routes are under `/api/room/`. Send `Authorization: Bearer <access>` except join, login, and the webhook.

| Method | Path | What it does |
|---|---|---|
| POST | `/api/room/join/` | Create an 18+ account and return tokens |
| POST | `/api/room/login/` | Username or email, plus password |
| GET, PATCH | `/api/room/me/` | Profile and onboarding |
| POST | `/api/room/me/delete/` | Delete the account. Body: `{ "username": "..." }` |
| POST | `/api/room/password/reset/` | Start a reset. In `DEBUG`, the response includes `code` |
| POST | `/api/room/password/reset/confirm/` | `{ "email", "code", "password" }` |
| GET | `/api/room/people/` | Onboarded students, excluding blocks |
| POST | `/api/room/people/<id>/choice/` | `like`, `pass`, or `super` |
| POST | `/api/room/people/<id>/block/` | Block |
| POST | `/api/room/people/<id>/report/` | Report, keep a text copy, and block |
| GET | `/api/room/reports/` | Copies kept for the signed-in student |
| GET, POST | `/api/room/messages/` | Mutual chat. Eight messages a minute |
| GET, POST | `/api/room/plans/` | List plans, or host one |
| POST | `/api/room/plans/<id>/going/` | I'll be there |
| GET, POST | `/api/room/circles/` | List circles, or start one |
| POST | `/api/room/circles/<id>/join/` | Join or leave |
| POST | `/api/room/checkout/` | Start Paystack. Body: `{ "plan": "plus" \| "premium", "phone": "024…" }` |
| POST | `/api/room/paystack/webhook/` | Paystack signature, `x-paystack-signature` |
| POST | `/api/room/rewind/` and `/api/room/boost/` | Plus tools. Premium gets five rewinds |
| GET | `/api/room/inbox/` and `/api/room/insights/` | Chats, and counts for views, interest, and saves |
| POST | `/api/room/plans/<id>/mark/` | After a plan, mark one person who went |

Set `PAYSTACK_SECRET_KEY` and point the Paystack webhook at `https://<host>/api/room/paystack/webhook/`.

## Run

```bash
python -m venv env
source env/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py test room
python manage.py runserver
```

Copy `.env.example` to `.env` first. Postgres is the database to use outside a local check. Do not call the old `/auth/`, `/profile/`, `/payment/`, `/account/`, `/premium/`, or `/campus/` paths. They are not routed.
