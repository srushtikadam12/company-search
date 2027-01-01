"""FileSure backend: stores an uploaded CSV in SQLite and searches it."""
import csv
import io
import json
import os
import re
import secrets
import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

BASE = Path(__file__).parent
DB_PATH = os.getenv("FILESURE_DB", str(BASE / "filesure.db"))
UPLOAD_KEY = os.getenv("UPLOAD_KEY", "")
MAX_BYTES = 20 * 1024 * 1024

NAME_HEADERS = {"companyname", "name"}
OLD_NAME_HEADERS = {"oldname", "oldnames", "previousnames", "previousname", "formernames"}
STATE_HEADERS = {"state", "companystate", "companystatecode", "registeredstate"}
CIN_HEADERS = {
    "cin", "companynumber", "cinnumber", "cinno", "companycin", "corporateidentificationnumber",
    "corporateidentificationno", "corporateidentitynumber", "corporateidentityno", "cinllpin", "llpin",
}
CIN_PATTERN = re.compile(r"^[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}$")
ALIASES = {"pvt": "private", "ltd": "limited"}

app = FastAPI(title="FileSure API")


def connect():
    db = sqlite3.connect(DB_PATH)
    db.execute("CREATE TABLE IF NOT EXISTS dataset (id INTEGER PRIMARY KEY CHECK (id = 1), version TEXT, header TEXT, rows TEXT)")
    return db


def header_key(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def normalise(text):
    return " ".join("".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in text.lower()).split())


def compact(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def find_column(header, names):
    return next((i for i, h in enumerate(header) if header_key(h) in names), None)


def cin_column(header, rows):
    named = find_column(header, CIN_HEADERS)
    hits = [sum(bool(CIN_PATTERN.match(compact(r[i]).upper())) for r in rows if i < len(r)) for i in range(len(header))]
    best = max(range(len(header)), key=hits.__getitem__)
    if hits[best] and (named is None or hits[named] < hits[best]):
        return best
    return named


_cache = {"version": None, "header": [], "rows": [], "index": []}


def load():
    with closing(connect()) as db:
        found = db.execute("SELECT version FROM dataset").fetchone()
        version = found[0] if found else None
        if version == _cache["version"]:
            return _cache
        header, rows = [], []
        if version:
            _, header_json, rows_json = db.execute("SELECT version, header, rows FROM dataset").fetchone()
            header, rows = json.loads(header_json), json.loads(rows_json)
    index = []
    if rows:
        columns = [find_column(header, NAME_HEADERS), find_column(header, OLD_NAME_HEADERS),
                   find_column(header, STATE_HEADERS), cin_column(header, rows)]
        for row in rows:
            name, old, state, cin = [row[i] if i is not None and i < len(row) else "" for i in columns]
            index.append((normalise(name), [normalise(n) for n in old.split(";") if n.strip()],
                          normalise(state), compact(cin)))
    _cache.update(version=version, header=header, rows=rows, index=index)
    return _cache


def edit_distance(a, b):
    d = [[i] + [0] * len(b) for i in range(len(a) + 1)]
    d[0] = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def words_match(words, name):
    parts = name.split()

    def close(q, word):
        if q in word:
            return True
        limit = 2 if len(q) >= 7 else 1 if len(q) >= 4 else 0
        return limit > 0 and abs(len(q) - len(word)) <= limit and edit_distance(q, word) <= limit

    return all(any(close(q, w) for w in parts) for q in words)


def match(entry, words):
    name, old_names, state, cin = entry
    q = " ".join(words)
    if q.replace(" ", "") in cin:
        return "cin"
    if q in name or state == q:
        return "exact"
    if any(q in n for n in old_names):
        return "former"
    if words_match(words, name):
        return "fuzzy"
    if any(words_match(words, n) for n in old_names):
        return "former"
    return None


def as_company(data, i):
    return {"id": i, **dict(zip(data["header"], data["rows"][i]))}


@app.get("/")
def home():
    return FileResponse(BASE / "index.html")


@app.get("/api/health")
def health():
    return {"app": "filesure", "companies": len(load()["rows"])}


@app.get("/api/data")
def dataset():
    data = load()
    return {"rows": [data["header"], *data["rows"]] if data["rows"] else []}


@app.get("/api/search")
def search(q: str = ""):
    words = [ALIASES.get(w, w) for w in normalise(q[:200]).split()]
    if not q.strip():
        raise HTTPException(422, "Please enter a company name, former name or CIN.")
    data = load()
    results = []
    for i, entry in enumerate(data["index"]):
        kind = match(entry, words) if words else None
        if kind:
            results.append({"id": i, "type": kind})
    return {"count": len(results), "results": results}


@app.get("/api/companies/{cin}")
def company(cin: str):
    data = load()
    wanted = compact(cin)
    for i, entry in enumerate(data["index"]):
        if wanted and entry[3] == wanted:
            return as_company(data, i)
    raise HTTPException(404, "No company found with that CIN.")


@app.post("/api/upload")
def upload(request: Request, file: UploadFile, x_upload_key: str = Header("")):
    if UPLOAD_KEY:
        if not secrets.compare_digest(x_upload_key.encode(), UPLOAD_KEY.encode()):
            raise HTTPException(401, "Wrong or missing upload key.")
    elif request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Uploads are disabled. Set UPLOAD_KEY on the server.")

    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 20 MB.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")

    first_line = text.split("\n", 1)[0]
    delimiter = max([",", ";", "\t"], key=first_line.count)
    csv.field_size_limit(MAX_BYTES)
    try:
        table = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
                 if any(v.strip() for v in r)]
    except csv.Error as error:
        raise HTTPException(400, f"The file is not a valid CSV: {error}")
    if len(table) < 2:
        raise HTTPException(400, "The file has no data rows.")
    header = [h.strip() for h in table[0]]
    name_at = find_column(header, NAME_HEADERS)
    if name_at is None:
        raise HTTPException(400, 'No "Company Name" column was found in the first row.')
    rows = [r for r in table[1:] if name_at < len(r) and r[name_at].strip()]
    if not rows:
        raise HTTPException(400, "No rows have a company name.")

    with closing(connect()) as db, db:
        db.execute("INSERT OR REPLACE INTO dataset VALUES (1, ?, ?, ?)",
                   (secrets.token_hex(8), json.dumps(header), json.dumps(rows)))
    return {"loaded": len(rows), "skipped": len(table) - 1 - len(rows)}
