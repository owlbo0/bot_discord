"""Unit and end-to-end tests for the Turso Cloud (Hrana v2 HTTP) async driver."""
import base64
import os
import sqlite3
import unittest
from unittest.mock import patch

from aiohttp import web

from db import database
from db.turso_driver import TursoConnection, normalize_turso_url


def _encode_hrana_val(value):
    if value is None:
        return {"type": "null"}
    if isinstance(value, bytes):
        return {"type": "blob", "base64": base64.b64encode(value).decode("ascii")}
    if isinstance(value, float):
        return {"type": "float", "value": value}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    return {"type": "text", "value": str(value)}


def _decode_hrana_val(arg):
    arg_type = (arg or {}).get("type", "null")
    if arg_type == "null":
        return None
    if arg_type == "integer":
        return int(arg["value"])
    if arg_type == "float":
        return float(arg["value"])
    if arg_type == "blob":
        return base64.b64decode(arg["base64"])
    return arg.get("value", "")


class MockHranaServer:
    """Lightweight in-process Hrana v2 HTTP server backed by in-memory sqlite3."""

    def __init__(self, expected_token: str = "test-turso-token"):
        self.expected_token = expected_token
        self.conn = sqlite3.connect(":memory:")
        self.conn.isolation_level = None
        self.active_batons: set[str] = set()
        self.requests_seen: list[str] = []
        self._baton_seq = 0
        self.runner: web.AppRunner | None = None
        self.base_url: str = ""

    async def start(self) -> str:
        app = web.Application()
        app.router.add_post("/v2/pipeline", self._handle_pipeline)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        self.base_url = f"http://127.0.0.1:{port}"
        return self.base_url

    async def stop(self) -> None:
        if self.runner is not None:
            await self.runner.cleanup()
        self.conn.close()

    async def _handle_pipeline(self, request: web.Request) -> web.Response:
        if request.headers.get("Authorization") != f"Bearer {self.expected_token}":
            return web.Response(status=401, text="Unauthorized")

        payload = await request.json()
        baton = payload.get("baton")
        if baton and baton not in self.active_batons:
            return web.Response(status=400, text="Invalid baton")

        results = []
        keep_open = False
        for req in payload.get("requests", []):
            req_type = req.get("type")
            if req_type == "close":
                if baton:
                    self.active_batons.discard(baton)
                    baton = None
                results.append({"type": "ok", "response": {"type": "close"}})
                continue

            if req_type != "execute":
                results.append({"type": "error", "error": {"message": f"Unsupported request type: {req_type}"}})
                continue

            stmt = req.get("stmt", {})
            sql = stmt.get("sql", "")
            self.requests_seen.append(sql)
            args = [_decode_hrana_val(a) for a in stmt.get("args", [])]
            try:
                cur = self.conn.cursor()
                cur.execute(sql, args)
                cols = [{"name": d[0]} for d in (cur.description or [])]
                rows = [[_encode_hrana_val(cell) for cell in row] for row in cur.fetchall()]
                results.append(
                    {
                        "type": "ok",
                        "response": {
                            "type": "execute",
                            "result": {
                                "cols": cols,
                                "rows": rows,
                                "affected_row_count": max(cur.rowcount, 0),
                                "last_insert_rowid": str(cur.lastrowid) if cur.lastrowid else None,
                            },
                        },
                    }
                )
                upper_sql = sql.strip().upper()
                if upper_sql.startswith(("COMMIT", "END", "ROLLBACK")) and "SAVEPOINT" not in upper_sql:
                    if baton:
                        self.active_batons.discard(baton)
                    baton = None
                    keep_open = False
                elif self.conn.in_transaction:
                    keep_open = True
                    if not baton:
                        self._baton_seq += 1
                        baton = f"baton-{self._baton_seq}"
                        self.active_batons.add(baton)
            except sqlite3.Error as exc:
                results.append({"type": "error", "error": {"message": str(exc)}})

        if not keep_open and baton:
            self.active_batons.discard(baton)
            baton = None

        return web.json_response({"baton": baton, "base_url": self.base_url, "results": results})


class TestTursoDriver(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.server = MockHranaServer()
        self.base_url = await self.server.start()

    async def asyncTearDown(self):
        await self.server.stop()

    def test_normalize_turso_url(self):
        self.assertEqual(normalize_turso_url("libsql://my-db.turso.io/"), "https://my-db.turso.io")
        self.assertEqual(normalize_turso_url("wss://my-db.turso.io "), "https://my-db.turso.io")
        self.assertEqual(normalize_turso_url("http://127.0.0.1:8080/"), "http://127.0.0.1:8080")
        self.assertEqual(normalize_turso_url("my-db.turso.io"), "https://my-db.turso.io")
        self.assertEqual(normalize_turso_url(""), "")

    async def test_connection_crud_row_and_skips_tuning_pragmas(self):
        async with TursoConnection(self.base_url, "test-turso-token") as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA busy_timeout=10000")
            self.assertEqual(self.server.requests_seen, [])

            await db.executescript(
                """
                -- comment before table
                CREATE TABLE items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    payload BLOB,
                    score REAL,
                    active INTEGER
                );
                INSERT INTO items (name, payload, score, active) VALUES ('alpha;beta', X'4142', 9.5, 1);
                """
            )
            cur = await db.execute(
                "INSERT INTO items (name, payload, score, active) VALUES (?, ?, ?, ?)",
                ("gamma", b"xy", 4.25, True),
            )
            self.assertEqual(cur.lastrowid, 2)

            rows = await db.execute_fetchall("SELECT id, name, payload, score, active FROM items ORDER BY id ASC")
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["name"], "alpha;beta")
            self.assertEqual(rows[0]["NAME"], "alpha;beta")
            self.assertEqual(rows[0][1], "alpha;beta")
            self.assertEqual(rows[1]["payload"], b"xy")
            self.assertEqual(rows[1]["active"], 1)
            self.assertEqual(dict(rows[1])["score"], 4.25)

    async def test_transactions_commit_and_rollback(self):
        async with TursoConnection(self.base_url, "test-turso-token") as db:
            await db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
            await db.execute("BEGIN IMMEDIATE")
            await db.execute("INSERT INTO notes (body) VALUES (?)", ("rolled-back",))
            await db.rollback()
            rows = await db.execute_fetchall("SELECT body FROM notes")
            self.assertEqual(rows, [])

            await db.execute("BEGIN")
            await db.execute("INSERT INTO notes (body) VALUES (?)", ("persisted",))
            await db.commit()
            rows = await db.execute_fetchall("SELECT body FROM notes")
            self.assertEqual([r["body"] for r in rows], ["persisted"])
            self.assertEqual(self.server.active_batons, set())

    async def test_sqlite_error_mapping(self):
        async with TursoConnection(self.base_url, "test-turso-token") as db:
            await db.execute("CREATE TABLE uniq (id INTEGER PRIMARY KEY, code TEXT UNIQUE)")
            await db.execute("INSERT INTO uniq (code) VALUES (?)", ("dup",))
            with self.assertRaises(sqlite3.IntegrityError):
                await db.execute("INSERT INTO uniq (code) VALUES (?)", ("dup",))
            with self.assertRaises(sqlite3.OperationalError):
                await db.execute("SELECT * FROM missing_table_xyz")

    async def test_database_initialize_targets_and_curated_search_over_turso(self):
        with patch.dict(
            os.environ,
            {
                "TURSO_DATABASE_URL": self.base_url,
                "TURSO_AUTH_TOKEN": "test-turso-token",
            },
        ):
            database._TURSO_LOGGED = False
            init_db = await database.initialize()
            try:
                await database.set_setting(init_db, "reminder_channel_id", "999", guild_id="guild-1")
                await init_db.commit()
                self.assertEqual(
                    await database.get_setting(init_db, "reminder_channel_id", guild_id="guild-1"),
                    "999",
                )
            finally:
                await init_db.close()

            async with database.connection() as db:
                await db.execute(
                    "INSERT INTO user_targets (discord_id, category_name, target_value, target_date) VALUES (?, ?, ?, ?)",
                    ("12345", "Study", "2h", "2026-12-12"),
                )
                await db.execute(
                    "INSERT INTO curated_resources (guild_id, user_id, kind, title, url, domain, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    ("guild-1", "1", "study", "Lập trình Python bất đồng bộ", "https://docs.python.org/3/library/asyncio.html", "docs.python.org", "Tài liệu asyncio"),
                )
                await db.commit()

            # Simulate a fresh container opening a brand new connection
            async with database.connection() as db2:
                rows = await db2.execute_fetchall("SELECT category_name, target_value FROM user_targets WHERE discord_id = ?", ("12345",))
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["category_name"], "Study")
                self.assertEqual(rows[0]["target_value"], "2h")

            found = await database.search_curated_resources("guild-1", "study", "python bat dong bo")
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["domain"], "docs.python.org")

    async def test_pipeline_retries_once_on_stateless_server_disconnected(self):
        import aiohttp
        from unittest.mock import patch

        class _OkResp:
            status = 200

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args):
                return False

            async def json(self, content_type=None):
                return {
                    "baton": None,
                    "results": [{"type": "ok", "response": {"type": "execute", "result": {"cols": [{"name": "x"}], "rows": [[{"type": "integer", "value": "42"}]], "affected_row_count": 0}}}],
                }

        calls = {"n": 0}

        class _FakeSession:
            closed = False

            def post(self, *_args, **_kwargs):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise aiohttp.ServerDisconnectedError()
                return _OkResp()

        with patch("db.turso_driver._get_http_session", return_value=_FakeSession()):
            async with TursoConnection(self.base_url, "test-turso-token") as db:
                rows = await db.execute_fetchall("SELECT 42 AS x")
                self.assertEqual(rows[0]["x"], 42)
                self.assertEqual(calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
