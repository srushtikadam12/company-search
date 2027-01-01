# FileSure

A company search and comparison tool that runs entirely in the browser. Upload a CSV of company records, then search, filter and compare them.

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

Open `index.html` in a modern browser. An internet connection is needed for styling and fonts.

## CSV format

The first row must be a header row. A company name column (`name` or `Company Name`) is required. Common columns include:

| Data | Example header |
|---|---|
| CIN | `company_number` or `CIN` |
| Previous names (separate with `;`) | `old_name` |
| State | `state` |
| Incorporation date | `incorporated` |
| Status | `status` |
| Paid-up capital | `paid_up_capital_inr` |

Dates can be `YYYY-MM-DD` or day-first, such as `DD/MM/YYYY`. The maximum file size is 20 MB.

## Privacy

The CSV is processed in your browser and is not sent to a server. The data is cleared when the page is refreshed or closed.

## Limitations

- Sign-in is a placeholder and does not authenticate anyone.
- There is no backend or database.
- Records are not verified against any official registry.
- Styling uses the Tailwind CDN, which Tailwind does not recommend for production.

## Built with

HTML, JavaScript and Tailwind CSS.
