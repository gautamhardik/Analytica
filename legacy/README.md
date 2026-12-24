# Legacy files

Kept for reference only. Nothing here is used, tested or deployed.

| Files | Replaced by | Why |
|---|---|---|
| `sql/reporting_*.sql`, `sql/create_stored_procedures.sql`, `sql/2024*_*.sql` | `backend/app/core/warehouse.py` | Derived tables had several conflicting definitions; the procedure's `TRUNCATE` committed implicitly, so it was not atomic |
| `sql/indexes.sql` | `SQL/create_dimensions.sql`, `SQL/create_fact.sql` | `CREATE INDEX IF NOT EXISTS` is not valid MySQL |
| `scripts/test_*.py`, `scripts/*filter*.py`, `scripts/check_*.py` | `tests/api/` | Manual print scripts, not tests |
| `scripts/start.sh` | `Dockerfile` | Ran MySQL, API and web server in one container as root |
| `scripts/requirements.lock` | `backend/requirements.txt` | A dump of a whole Anaconda installation with local paths |
| `scripts/experiment_*.py`, `ml_v1/` | `ML/train_*.py`, `backend/app/ml/` | First-generation models; the 30-day forecast was off by one day and froze its inputs, and personas were named after recency differences that do not exist |
