# FileSure

A company search and comparison tool for uploaded CSV records.

## Live demo

[Open FileSure Company Search](https://srushtikadam12.github.io/company-search/)

## Features

- CSV upload, with an empty state until a file is loaded
- Search by company name, previous name or CIN
- Typo-tolerant name search
- Filters for status, state and incorporation year
- Company profiles and side-by-side comparison
- CSV export of search results

## Run it

**With the FastAPI backend** (data is saved):

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Then open http://127.0.0.1:8000. API documentation is at http://127.0.0.1:8000/docs.

**Without a backend:** open `index.html` in a browser. Data stays in that tab only.

An internet connection is needed for styling and fonts.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/upload` | Upload a CSV, replacing the stored data |
| GET | `/api/search?q=` | Search by name, previous name or CIN |
| GET | `/api/companies/{cin}` | Get one company |
| GET | `/api/data` | Get all stored rows |

## Deploying

Set the `UPLOAD_KEY` environment variable to a long secret. Without it, uploads are accepted only from the same computer.

Anyone who can reach the server can read the stored data. There is no user sign-in.

## CSV format

The first row must be a header row. A company name column (`name` or `Company Name`) is required.

Dates can be `YYYY-MM-DD` or day-first, such as `DD/MM/YYYY`. The maximum file size is 20 MB.

## Privacy

Without the backend, the CSV stays in your browser. With the backend, it is stored on the server in `filesure.db`.

## Limitations

- Sign-in is a placeholder and does not authenticate anyone.
- Records are not verified against any official registry.
- Styling uses the Tailwind CDN, which Tailwind does not recommend for production.
