# Restaurant ERP — SaaS Platform

A commercial-grade, multi-tenant Restaurant ERP SaaS built with:

- **Python 3.13+** · **Django 5+** · **Django REST Framework**
- **PostgreSQL** · **Redis** · **Celery** · **Django Channels**

---

## Project Status

🚧 **Under active development.**

---

## Architecture Overview

This project follows a **Clean Architecture / Domain-Driven Design** approach:

- Business logic lives exclusively in **Service classes**
- Views are thin — validate input, call services, return responses
- Database mutations go through **movement/event records**, never direct quantity updates
- Multi-tenant isolation enforced at the data and middleware layers

### Domain Applications

| Domain | Responsibility |
|---|---|
| `authentication` | Login, JWT, refresh, MFA |
| `organization` | Tenants, companies, branches |
| `procurement` | Suppliers, purchase orders, receiving |
| `inventory` | Stock, movements, adjustments |
| `production` | Kitchen workflow, batch production |
| `recipes` | Ingredient lists, cost costing |
| `pos` | Orders, tables, payments |
| `finance` | Accounts, transactions, GL |
| `reporting` | Aggregated reports, exports |
| `dashboard` | Real-time KPI summaries |
| `notifications` | Push, email, in-app alerts |
| `audit` | Full event log, change history |
| `common` | Shared mixins, base models, utilities |

---

## Getting Started

> Full setup guide coming soon.

```bash
# 1. Clone
git clone <remote-url>
cd restaurant_erp

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements/dev.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your database credentials

# 5. Run migrations
python manage.py migrate

# 6. Start dev server
python manage.py runserver
```

---

## Contributing

Branch naming convention:

- `feature/<ticket-id>-short-description`
- `fix/<ticket-id>-short-description`
- `chore/<description>`

All commits must follow **Conventional Commits** specification.

---

## License

Proprietary — All rights reserved.
