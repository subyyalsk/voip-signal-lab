"""Shared HTTP conventions for this repository, plus single-node SQLite storage."""
import os
import hmac
import sqlite3
import json
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv("DATA_DIR", ROOT / "data"))
DB = DATA / "app.sqlite"
PROD = os.getenv("APP_ENV", "demo") == "production"
TOKEN = os.getenv("APP_TOKEN", "" if PROD else "local-demo")
if not TOKEN.isascii() or not TOKEN.strip() or (PROD and len(TOKEN) < 32):
    raise RuntimeError("Set a random ASCII APP_TOKEN of 32+ characters in production.")


@contextmanager
def database(write=False):
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=8)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON")
        if write:
            con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def create_app(name, schema):
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(schema)
    app = FastAPI(title=name, version="1.0.0", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/assets", StaticFiles(directory=ROOT / "public"), name="assets")

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        def deny(status, detail):
            return JSONResponse({"detail": detail}, status_code=status, headers={"Cache-Control": "no-store"})

        if request.url.path.startswith("/api/"):
            supplied = request.headers.get("authorization", "").encode()
            if not hmac.compare_digest(supplied, f"Bearer {TOKEN}".encode()):
                return deny(401, "Enter the operator token.")
        if request.method in {"PUT", "PATCH", "POST"}:
            try:
                size = int(request.headers.get("content-length", "-1"))
            except ValueError:
                return deny(400, "Invalid size")
            if size < 0 or "transfer-encoding" in request.headers:
                return deny(411, "Send a known content length")
            if size > 4_000_000:
                return deny(413, "Payload exceeds the 4 MB request limit.")
            if size and request.headers.get("content-type", "").split(";")[0] != "application/json":
                return deny(415, "JSON required")
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            "Referrer-Policy": "no-referrer"
        })
        return response

    @app.get("/")
    def index():
        return FileResponse(ROOT / "public" / "index.html")

    @app.get("/healthz")
    def health():
        with database() as db:
            db.execute("SELECT count(*) FROM sqlite_master").fetchone()
        return {"status": "ok", "app": name}

    @app.get("/mode")
    def mode():
        return {"demo": not PROD, "quick": not PROD and TOKEN == "local-demo"}

    @app.get("/api/schema")
    def openapi():
        return app.openapi()

    @app.exception_handler(sqlite3.Error)
    async def db_error(request, exc):
        return JSONResponse({"detail": "Storage is unavailable. Check disk and locks."}, status_code=503)

    return app


def serve(app, port):
    import uvicorn
    uvicorn.run(app, host="0.0.0.0" if PROD else "127.0.0.1", port=int(os.getenv("PORT", port)),
                proxy_headers=False, timeout_keep_alive=5, limit_concurrency=64, server_header=False)
