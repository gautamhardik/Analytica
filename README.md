<div align="center">

<a href="https://analytica-alpha.vercel.app"><img src="DOCS/media/hero.webp" width="100%" alt="Thousands of points of light rearrange from a galaxy of orders into columns of time, a map of Brazil, planets of products, a cloud of customers and a forecast"></a>

# Analytica

**A real marketplace you can fly through.**<br>
98,666 orders become points of light that rearrange into time, places, products, people and a forecast.

<a href="https://analytica-alpha.vercel.app"><img src="DOCS/media/open-app.svg" width="270" alt="Open the live app"></a>

[![CI](https://github.com/gautamhardik/Analytica/actions/workflows/ci.yml/badge.svg)](https://github.com/gautamhardik/Analytica/actions/workflows/ci.yml)
![Next.js](https://img.shields.io/badge/Next.js_16-0a1310?logo=nextdotjs&logoColor=f3ede2)
![three.js](https://img.shields.io/badge/three.js-0a1310?logo=threedotjs&logoColor=f3ede2)
![FastAPI](https://img.shields.io/badge/FastAPI-0a1310?logo=fastapi&logoColor=1fb5a2)
![Postgres on Neon](https://img.shields.io/badge/Postgres_on_Neon-0a1310?logo=postgresql&logoColor=8d97ff)
![Vercel](https://img.shields.io/badge/Vercel-0a1310?logo=vercel&logoColor=f3ede2)
[![MIT](https://img.shields.io/badge/license-MIT-f2b632?labelColor=0a1310)](LICENSE)

<img src="DOCS/media/numbers.svg" width="100%" alt="98,666 orders, R$ 15.84M revenue, 95,420 customers, 24,000 points of light, 9 worlds to explore">

</div>



https://github.com/user-attachments/assets/1ca021b3-0415-4f78-881d-252aeff68334




## Nine worlds, one universe

There are no pages of charts. One 3D scene stays with you, and the same 24,000 lights fly into a new shape for every question. Click a picture to go there.

<table>
<tr>
<td width="33%"><a href="https://analytica-alpha.vercel.app/"><img src="DOCS/media/marketplace.jpg" alt="Marketplace"></a><br><b>Marketplace</b><br><sub>Every order as light, the oldest at the centre</sub></td>
<td width="33%"><a href="https://analytica-alpha.vercel.app/time/"><img src="DOCS/media/time.jpg" alt="Time"></a><br><b>Time</b><br><sub>Each month is a column; pick one to filter everything</sub></td>
<td width="33%"><a href="https://analytica-alpha.vercel.app/map/"><img src="DOCS/media/map.jpg" alt="Map"></a><br><b>Map</b><br><sub>19,004 zip codes at their real coordinates</sub></td>
</tr>
<tr>
<td><a href="https://analytica-alpha.vercel.app/products/"><img src="DOCS/media/products.jpg" alt="Products"></a><br><b>Products</b><br><sub>72 categories as planets, sized by revenue</sub></td>
<td><a href="https://analytica-alpha.vercel.app/people/"><img src="DOCS/media/people.jpg" alt="People"></a><br><b>People</b><br><sub>Four customer groups found by clustering</sub></td>
<td><a href="https://analytica-alpha.vercel.app/future/"><img src="DOCS/media/future.jpg" alt="Future"></a><br><b>Future</b><br><sub>A 40-day forecast, its error range and a what-if slider</sub></td>
</tr>
<tr>
<td><a href="https://analytica-alpha.vercel.app/briefing/"><img src="DOCS/media/briefing.jpg" alt="Briefing"></a><br><b>Briefing</b><br><sub>A guided tour through every finding</sub></td>
<td><a href="https://analytica-alpha.vercel.app/reports/"><img src="DOCS/media/reports.jpg" alt="Reports"></a><br><b>Reports</b><br><sub>Five tables to page through or download in full</sub></td>
<td><a href="https://analytica-alpha.vercel.app/engine/"><img src="DOCS/media/engine.jpg" alt="Engine"></a><br><b>Engine</b><br><sub>Is everything running, and can the models be trusted?</sub></td>
</tr>
</table>

### Things to try

| | |
|---|---|
| **Search anything** | Press <kbd>Ctrl</kbd> <kbd>K</kbd> and type `bahia`, `toys` or `2017-11` |
| **Filter the whole universe** | By month, state, category, customer group or seller. Every world follows |
| **Share a view** | The link keeps your filters: [Bahia on the map](https://analytica-alpha.vercel.app/map/?state=BA) |
| **Turn the sound on** | Top right: a quiet background tone, and sounds that answer your clicks |
| **Take the tour** | [Briefing](https://analytica-alpha.vercel.app/briefing/), then *Take the guided tour* |

It also works on phones, with a keyboard, with reduced motion, and as a readable page when 3D is not available.

## How it works

<img src="DOCS/media/architecture.svg" width="100%" alt="CSV files go through a Polars ETL into Postgres on Neon. A read-only FastAPI service on Vercel answers from derived tables, and a Next.js and three.js app shows the answers. Model training reads Postgres and feeds the API.">

- **Nothing is made up.** When the API fails, the app says so. It never falls back to sample data.
- **An import cannot break the site.** Every check runs before the first write, and the write is one transaction.
- **The public site can only read.** Its database login has no permission to change anything.
- **Growth is only claimed when it is real.** Months with missing days are never compared.

## The models, honestly

<img src="DOCS/media/forecast.svg" width="100%" alt="Forecast error on unseen months: average of the last four matching weekdays 26.9%, Random Forest 29.0%, LightGBM 29.2%, same day last week 36.7%">

The winner was picked on earlier validation months, then checked on the later test months shown above. Its range covered 86% of the test days. With under two years of history, treat it as a baseline, not a promise.

The four customer groups come from K-Means with a silhouette score of 0.32, which means they overlap at the edges.

<details>
<summary><b>All model results</b></summary>

| Method | Validation error (WAPE) | Test error (WAPE) |
|---|---|---|
| **Average of the last 4 matching weekdays (used)** | **16.0%** | **26.9%** |
| Random Forest | 20.9% | 29.0% |
| LightGBM | 23.1% | 29.2% |
| Same day last week | 24.2% | 36.7% |

</details>

<details>
<summary><b>Limits of the data</b></summary>

- Orders run from September 2016 to September 2018. The first and last months are partial.
- The source tables used here have no order status, so cancelled orders count as revenue.
- 97% of customers bought once, so the "Repeat" and "VIP" groups are small.

</details>

## Run your own

You need [Docker](https://www.docker.com/).

```bash
git clone https://github.com/gautamhardik/Analytica.git
cd Analytica
cp .env.example .env          # fill in the two passwords
docker compose up -d --build
```

Open http://localhost:3000. The first start builds the images and loads the data, which takes a few minutes.

<details>
<summary><b>Put it online with Neon and Vercel</b></summary>

Both free plans are enough. The database uses about 190 MB.

1. Create a Postgres 17 database on [Neon](https://neon.com) and put its direct connection string in `.env` as `DATABASE_URL`.
2. Fill it, create the read-only login, and build the derived tables:
   ```bash
   pip install -r backend/requirements.txt -r ETL/requirements.txt
   python -m ETL.seed
   psql "$DATABASE_URL" -v password="a-long-password" -f SQL/read_only_role.sql
   cd backend && python -m app.cli refresh
   ```
   The last command reads `DATABASE_URL` from the environment or from `backend/.env`.
3. Create a Vercel project and set these for production:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | the pooled string with the `analytica_reader` login |
   | `APP_ENV` | `production` |
   | `WAREHOUSE_READ_ONLY` | `true` |
   | `WAREHOUSE_CHECK_SECONDS` | `0` |
   | `CDN_CACHE_SECONDS` | `3600` |
   | `CLIENT_IP_HEADER` | `x-vercel-forwarded-for` |

4. Run `vercel deploy --prod`. [vercel.json](vercel.json) runs the app and the API as two services on one address.

The built-in rate limit counts per server process, so on Vercel add a rate-limit rule in the project's firewall.

</details>

<details>
<summary><b>Develop and test</b></summary>

Python 3.13 and Node 22.

```bash
pip install -r backend/requirements.txt -r backend/requirements-dev.txt -r ML/requirements.txt
ruff check . && pytest

cd frontend
npm ci
npm run lint && npx tsc --noEmit && npm test
NEXT_PUBLIC_DEMO_MODE=true npm run dev      # saved answers, no database needed
```

The integration tests build a small warehouse and compare the API with answers worked out by hand. They run when you give them a Postgres server: `TEST_DATABASE_URL=postgresql://postgres:...@127.0.0.1:5432/postgres pytest`.

After changing an API response, run `python -m scripts.export_openapi` and `npm run types`. CI fails if you forget.

New source files go in `DATA/raw/`; load them with `docker compose --profile etl run --rm etl`. Retrain with `python -m ML.retrain`.

</details>

<details>
<summary><b>What is where</b></summary>

| Folder | Contents |
|---|---|
| `frontend/` | The app: Next.js, React and three.js |
| `backend/` | The API; its reference is at `/docs` when `APP_ENV` is not `production` |
| `ETL/` | Extract, transform, validate, then load in one transaction |
| `SQL/` | Star schema, views, checks and the seed |
| `ML/` | Training for the forecast and the customer groups |
| `tests/` | ETL, API unit and API integration tests |
| `DOCS/` | Data dictionary, warehouse design and [project chronicle](DOCS/PROJECT_CHRONICLE.md) |
| `legacy/` | First-generation scripts and models, not used |

</details>

---

<div align="center">

Data: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) · Code: [MIT](LICENSE)

</div>
