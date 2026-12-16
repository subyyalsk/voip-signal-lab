import csv
import json
import time
from typing import Literal
from uuid import uuid4
from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict

from base import create_app, database, serve
from analyze import analyze, FIXTURES

app = create_app("SignalLab", """
CREATE TABLE IF NOT EXISTS reports(
  id TEXT PRIMARY KEY, at INTEGER NOT NULL, title TEXT, kind TEXT, result TEXT
);
""")
Kind = Literal["cdr", "sip", "rtp"]


class Upload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Kind
    title: str = Field(min_length=1, max_length=60)
    csv_text: str = Field(min_length=1, max_length=3000000)


@app.get("/api/examples/{kind}")
def example(kind: Kind):
    return {"csv": (FIXTURES / (kind + ".csv")).read_text()}


@app.post("/api/reports",status_code=201)
def upload(form: Upload):
    try:
        result = analyze(form.kind, form.csv_text)
    except (ValueError, csv.Error, OverflowError) as exc:
        msg = str(exc)
        if msg.startswith("could not convert"):
            msg = "Check the numeric fields in your CSV"
        raise HTTPException(422, msg[:130]) from None
    encoded = json.dumps(result)
    if len(encoded)>5_000_000:
        raise HTTPException(413, "Split this report into smaller time windows.")
    ident = uuid4().hex
    now = int(time.time())
    with database(True) as db:
        db.execute("INSERT INTO reports VALUES(?,?,?,?,?)", (ident, now, form.title, form.kind, encoded))
    return {"id":ident,"at":now,"title":form.title,"result":result}


@app.get("/api/reports")
def listing():
    with database() as db:
        return [dict(x) for x in db.execute("SELECT id,at,title,kind FROM reports ORDER BY rowid DESC LIMIT 50")]


@app.get("/api/reports/{ident}")
def detail(ident: str):
    with database() as db:
        row = db.execute("SELECT * FROM reports WHERE id=?",(ident,)).fetchone()
    if not row:
        raise HTTPException(404,"Report not found")
    return {**dict(row),"result":json.loads(row["result"])}


@app.delete("/api/reports/{ident}")
def remove(ident: str):
    with database(True) as db:
        changes = db.execute("DELETE FROM reports WHERE id=?",(ident,)).rowcount
    if not changes:
        raise HTTPException(404,"Report not found")
    return {"removed":True}


if __name__ == "__main__":
    serve(app,8114)
