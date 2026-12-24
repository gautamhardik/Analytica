# Analytica

[![CI](https://github.com/gautamhardik/Analytica/actions/workflows/ci.yml/badge.svg)](https://github.com/gautamhardik/Analytica/actions/workflows/ci.yml)

Explore a real marketplace as a place, not a dashboard. 98,666 orders from the Olist marketplace in Brazil become 24,000 lights that rearrange into columns of time, a map, planets of products, a cloud of customers and a forecast.

Behind it: a Polars ETL, a MySQL star schema, a FastAPI service, two trained models and a Next.js + three.js app.

![The marketplace as a galaxy of orders](DOCS/media/marketplace.jpg)

| | |
|---|---|
| ![Map](DOCS/media/map.jpg) | ![Time](DOCS/media/time.jpg) |
| ![Products](DOCS/media/products.jpg) | ![People](DOCS/media/people.jpg) |

## Run it

You need Docker.

```bash
cp .env.example .env      # fill in the two passwords
docker compose up -d --build
```

Open http://localhost:3000. The first start loads the database and takes a few minutes. Only the web port is published, on this machine only.

To look at the app without a database, build the demo image. It uses saved API responses, says so on every screen, and supports one filter at a time:

```bash
docker build -t analytica-demo .
docker run --rm -p 7860:7860 analytica-demo
```

The [Hugging Face Space](https://huggingface.co/spaces/Hardik-25/Analytica) shows whichever version was last deployed there.

## What is in the app

| World | What it shows |
|---|---|
| Marketplace | Every order as light, oldest at the centre; headline numbers and what stands out |
| Time | Revenue by month; pick a column to filter everything by that month |
| Map | 19,004 zip codes at their real coordinates; pick a state |
| Products | 72 categories as planets sized by revenue, with sellers and price ranges |
| People | Four customer groups found by clustering, segments, and a lookup for one customer |
| Future | A 40-day forecast with its error range, a what-if slider and the models that lost |
| Briefing | A guided tour that flies through the findings and the recommended actions |
| Reports | Five tables, page by page or downloaded in full as CSV |
| Engine | Whether the API, database and cache are up, and whether the data has drifted |

Everywhere: filters by month, state, category, customer segment and seller; search with <kbd>Ctrl</kbd> <kbd>K</kbd>; links that keep the filters; optional sound; keyboard access; a still version for people who prefer reduced motion; and a readable page when WebGL is not available.

## How it works

```mermaid
flowchart LR
    CSV[Olist CSV files] -->|Polars ETL, validated before writing| DW[(MySQL star schema)]
    DW --> D[Derived tables, rebuilt when the data changes]
    DW --> T[Model training] --> A[Model files]
    D --> API[FastAPI]
    A --> API
    API <--> R[(Redis cache)]
    API --> W[nginx + Next.js + three.js]
```

| Folder | Contents |
|---|---|
| `ETL/` | Extract, transform, validate, then load in one transaction (`--dry-run` available) |
| `SQL/` | Star schema, views, checks and the seed dump |
| `ML/` | Training for the forecast and the customer groups |
| `backend/` | API; the interactive reference is at `/docs` when `APP_ENV` is not `production` |
| `frontend/` | The app |
| `tests/` | ETL, API unit and API integration tests |
| `DOCS/` | Data dictionary, warehouse design and [project chronicle](DOCS/PROJECT_CHRONICLE.md) |
| `legacy/` | First-generation scripts and models, not used |

## The models, honestly

**Forecast.** The deployed method is an average of the last four matching weekdays. LightGBM and Random Forest were trained for the same 40-day task and lost, so they are shown in the app but not used.

| Method | Validation error (WAPE) | Test error (WAPE) |
|---|---|---|
| **Four-week weekday average (deployed)** | **16.0%** | **26.9%** |
| Random Forest | 20.9% | 29.0% |
| LightGBM | 23.1% | 29.2% |

The range around the forecast covered 86% of the test days. With under two years of history, treat it as a baseline, not a promise.

**Customer groups.** K-Means with four groups. The silhouette score is 0.32, which means the groups overlap at the edges.

## Limits of the data

- Orders run from September 2016 to September 2018. The first and last months are partial, so growth is only computed between complete months.
- The warehouse has no order status, so cancelled orders count as revenue.
- 97% of customers bought once. "Repeat" and "VIP" groups are small.

## Develop

Python 3.13 and Node 22.

```bash
pip install -r backend/requirements.txt -r backend/requirements-dev.txt -r ML/requirements.txt
ruff check . && pytest

cd frontend
npm ci
npm run lint && npx tsc --noEmit && npm test
NEXT_PUBLIC_DEMO_MODE=true npm run dev
```

The integration tests build a small warehouse and compare the API with answers worked out by hand. They run when a MySQL server is given: `TEST_DB_HOST=127.0.0.1 TEST_DB_PASSWORD=... pytest`.

After changing an API response, run `python -m scripts.export_openapi` and then `npm run types`. CI fails if you forget.

New source files: put the CSVs in `DATA/raw/`, then `docker compose --profile etl run --rm etl`. The API notices the change and rebuilds its derived tables. Retrain with `python -m ML.retrain`.

## Data and license

Data: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Code: MIT.
