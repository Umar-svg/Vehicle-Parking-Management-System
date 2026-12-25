# Backend

FastAPI serves the API under `/api`. Start with [app/main.py](app/main.py), then follow [routes](app/api/routes) into [services](app/services) and [models](app/models). SQLAlchemy persists the data in MySQL InnoDB. Alembic tracks schema changes.

After [initial setup](../README.md#quick-start), run these commands individually from the repository root.

| Command | Purpose |
| --- | --- |
| `.\scripts\run_backend.ps1` | Start the API on port 8000 |
| `.\scripts\migrate.ps1` | Apply development migrations |
| `.\scripts\migrate.ps1 -TestDb` | Apply test migrations |
| `.\scripts\run_tests.ps1` | Run backend tests, including concurrent database operations |
| `.\backend\.venv\Scripts\python.exe scripts\verify_restart_persistence.py` | Check expiry and recovery after restart |

**Use disposable test data.** Verify that the test database differs from the development database before running tests or a restore drill. The demo reset script replaces development demo data.

When troubleshooting, check [health](http://localhost:8000/api/health), MySQL availability and the environment settings first. Review [Swagger UI](http://localhost:8000/api/docs) for the request schema. Protected operations require a valid session and changes require CSRF verification.
