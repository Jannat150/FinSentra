# API

All `/api` routes except `login` and `health` need the session cookie. Interactive docs: http://localhost:8000/docs

| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | /api/login, /api/logout | any | Session |
| GET | /api/me, /api/health | any | Current user, service check |
| GET | /api/overview, /api/transactions, /api/model | signed in | Dashboard data and evaluation |
| GET | /api/alerts, /api/alerts/{id} | signed in | Cases |
| GET | /api/alerts/{id}/report | signed in | Investigation report (Markdown) |
| PATCH | /api/alerts/{id} | analyst, admin | Status and notes |
| POST | /api/alerts/{id}/summary | analyst, admin | Assistant summary |
| POST | /api/score | signed in | Score one payment (read-only) |
| POST | /api/score/batch | signed in | Score up to 500 payments |
| POST | /api/simulate | signed in | What-if scenario |
| GET | /api/audit | admin | Audit log |
