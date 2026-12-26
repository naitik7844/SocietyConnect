# Contributing to SocietyConnect

Thanks for taking a look at the project! Bug reports, suggestions and focused pull requests are welcome.

## Getting set up

```bash
git clone https://github.com/naitik7844/SocietyConnect.git
cd SocietyConnect
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
cp .env.example .env            # edit with your local MySQL credentials
python scripts/init_db.py       # fresh local database (drops & recreates)
python scripts/seed_demo_data.py
python run.py
```

See the [README](README.md) for the full environment variable reference and [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) for the route map.

## Running the tests

The suite runs against an in-memory SQLite database — no MySQL or external services needed.

```bash
# macOS / Linux
PYTHONPATH=. python -W ignore -m unittest discover -s tests -q

# Windows PowerShell
$env:PYTHONPATH = (Get-Location).Path
.\.venv\Scripts\python.exe -W ignore -m unittest discover -s tests -q
```

CI runs the same command on Python 3.10, 3.11 and 3.12 for every push and pull request.

## Pull request checklist

- Keep changes focused — one feature or fix per PR.
- Add or update tests in `tests/` when behaviour changes; all 105 existing tests must stay green.
- Do **not** commit `.env` files, database dumps, uploaded files or real credentials.
- Do not change Razorpay payment verification or webhook logic without tests covering signature validation and idempotency.
- If you change routes, environment variables or database tables, update the matching document in `docs/` or `database/documentation/`.
- Run the JavaScript syntax check if you touch `app/static/js/`:

  ```bash
  node --check app/static/js/app.js
  node --check app/static/js/enhancements.js
  node --check app/static/js/sidebar.js
  ```

## Reporting bugs

Open an issue with:

1. What you expected to happen and what actually happened.
2. Steps to reproduce (URL, role/username used).
3. The error message or a screenshot, if available.

Please report security problems privately — see [SECURITY.md](SECURITY.md).
