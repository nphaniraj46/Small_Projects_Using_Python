# Stockroom | Inventory REST API

A Flask and SQLite portfolio app with a plain JavaScript dashboard. Each visitor receives six sample products. The API explorer displays real JSON responses for the current session.

## Try a stock transaction

1. Search for KB-101. Its opening stock is 18.
2. Click Adjust, enter -3 and use Sale as the reason. The new balance is 15.
3. Try -16. The API rejects the request with HTTP 409. The transaction log still shows one successful sale.
4. Try adding a new SKU, renaming it and deleting it at zero stock. Reset demo restores the original sample inventory.

## Run locally

Use Python 3.12 or newer in a virtual environment. In PowerShell, from the project folder, run

    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\.venv\Scripts\python -m pytest -q
    .\.venv\Scripts\python app.py

Open http://127.0.0.1:5000/ in the browser. On macOS or Linux use .venv/bin/python instead. The database-only tests also run without Flask via python -m unittest discover -s tests -p test_core.py.

## API

Use a cookie jar across requests. The first API call sets a signed session cookie. Send application/json on POST and PATCH.

| Method | Route | Input or result |
| --- | --- | --- |
| GET | /api/products | Optional q and status (all, available, low, out) |
| POST | /api/products | {"sku":"P-17","name":"Power bank","stock":8} |
| GET | /api/products/{id} | Product and available units |
| PATCH | /api/products/{id} | {"name":"Power bank 10K"} |
| DELETE | /api/products/{id} | Only when empty |
| POST | /api/products/{id}/stock | {"delta":-2,"reason":"Sale"} |
| GET | /api/transactions | Latest 50 movements, newest first, UTC |
| POST | /api/reset | {} restores sample data for this session |
| GET | /health | Liveness check |

The server returns 201 on creation, 400 on validation errors, 404 for missing products and 409 for duplicate SKUs or stock conflicts. Quantity changes and movement records use the same SQLite transaction. BEGIN IMMEDIATE serializes writers before checking stock. A failed adjustment rolls back both changes. Deleting an empty product preserves its movement history.

## Hosting

Use the project directory as the service root. The build command is pip install -r requirements.txt && python -m pytest -q. Start with gunicorn --workers 1 --threads 4 --bind 0.0.0.0:$PORT 'app:create_app()'. Set SECRET_KEY through the host for stable sessions, or the process generates a temporary key. DB_PATH defaults to inventory.db.

Designed for sample data only. Sessions expire after 24 hours of inactivity during subsequent API use. Local SQLite storage can reset on a host restart or redeploy. Keep one instance. Real stock management would require authenticated accounts, access controls, durable storage and rate limits.
