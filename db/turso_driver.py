"""Minimal pure-Python Turso (libSQL) Hrana v2 HTTP adapter compatible with aiosqlite."""
from __future__ import annotations

import asyncio
import base64
from datetime import date, datetime
import re
import sqlite3
from typing import Any
import weakref

import aiohttp

_LOCAL_SKIP_PRAGMAS = ("journal_mode", "synchronous", "temp_store", "busy_timeout")
_DML_PREFIXES = ("INSERT", "UPDATE", "DELETE", "REPLACE")
_TX_OPEN_RE = re.compile(r"^\s*BEGIN(?:\s+(?:DEFERRED|IMMEDIATE|EXCLUSIVE))?\b", re.I)
_TX_COMMIT_RE = re.compile(r"^\s*(?:COMMIT|END)\b", re.I)
_TX_ROLLBACK_RE = re.compile(r"^\s*ROLLBACK\b", re.I)
_LOOP_SESSIONS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, aiohttp.ClientSession] = weakref.WeakKeyDictionary()


def normalize_turso_url(raw_url: str) -> str:
    url = str(raw_url or "").strip()
    if not url:
        return ""
    if url.startswith("libsql://"):
        url = "https://" + url[len("libsql://"):]
    elif url.startswith("wss://"):
        url = "https://" + url[len("wss://"):]
    elif url.startswith("ws://"):
        url = "http://" + url[len("ws://"):]
    elif "://" not in url:
        url = "https://" + url
    url = url.rstrip("/")
    if url.endswith("/v2/pipeline"):
        url = url[:-len("/v2/pipeline")]
    return url


def _split_sql_script(script: str) -> list[str]:
    """Split a SQL script by semicolons outside string literals, identifiers, and comments."""
    statements: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(script)
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False

    while i < n:
        ch = script[i]
        nxt = script[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                buf.append(ch)
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
            else:
                i += 1
            continue
        if in_single:
            buf.append(ch)
            if ch == "'" and nxt == "'":
                buf.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_single = False
            i += 1
            continue
        if in_double:
            buf.append(ch)
            if ch == '"' and nxt == '"':
                buf.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_double = False
            i += 1
            continue

        if ch == "-" and nxt == "-":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == "'":
            in_single = True
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_double = True
            buf.append(ch)
            i += 1
            continue
        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf.clear()
            i += 1
            continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def _encode_arg(val: Any) -> dict[str, Any]:
    if val is None:
        return {"type": "null"}
    if isinstance(val, bool):
        return {"type": "integer", "value": "1" if val else "0"}
    if isinstance(val, int):
        return {"type": "integer", "value": str(val)}
    if isinstance(val, float):
        return {"type": "float", "value": float(val)}
    if isinstance(val, (bytes, bytearray, memoryview)):
        return {"type": "blob", "base64": base64.b64encode(bytes(val)).decode("ascii")}
    if isinstance(val, (datetime, date)):
        return {"type": "text", "value": val.isoformat()}
    return {"type": "text", "value": str(val)}


def _decode_cell(cell: dict[str, Any] | None) -> Any:
    if not cell:
        return None
    ctype = cell.get("type")
    if ctype == "null":
        return None
    if ctype == "integer":
        return int(cell["value"])
    if ctype == "float":
        return float(cell["value"])
    if ctype == "blob":
        return base64.b64decode(cell.get("base64") or "")
    return str(cell.get("value") or "")


def _map_sqlite_error(message: str) -> sqlite3.Error:
    low = (message or "").lower()
    if any(tok in low for tok in ("unique constraint", "not null constraint", "check constraint", "foreign key constraint", "constraint failed")):
        return sqlite3.IntegrityError(message)
    if any(tok in low for tok in ("no such ", "syntax error", "locked", "busy", "cannot start a transaction")):
        return sqlite3.OperationalError(message)
    return sqlite3.DatabaseError(message)


def _needs_implicit_tx(sql: str) -> bool:
    stripped = sql.lstrip()
    head = stripped.split(None, 1)[0].upper() if stripped else ""
    return head in _DML_PREFIXES


def _is_skipped_pragma(sql: str) -> bool:
    stripped = sql.lstrip()
    if not stripped.upper().startswith("PRAGMA"):
        return False
    body = stripped[6:].strip().lower()
    return any(body.startswith(p) for p in _LOCAL_SKIP_PRAGMAS)


class TursoRow:
    """sqlite3.Row-compatible row supporting index, slice, column-name, and dict(row)."""

    __slots__ = ("_cols", "_lower_cols", "_vals")

    def __init__(self, cols: list[str], vals: tuple[Any, ...]):
        self._cols = cols
        self._lower_cols = [c.lower() for c in cols]
        self._vals = vals

    def keys(self) -> list[str]:
        return list(self._cols)

    def __len__(self) -> int:
        return len(self._vals)

    def __iter__(self):
        return iter(self._vals)

    def __getitem__(self, key: int | slice | str) -> Any:
        if isinstance(key, (int, slice)):
            return self._vals[key]
        if isinstance(key, str):
            try:
                return self._vals[self._cols.index(key)]
            except ValueError:
                try:
                    return self._vals[self._lower_cols.index(key.lower())]
                except ValueError as exc:
                    raise IndexError(f"No item with that key: {key}") from exc
        raise TypeError("indices must be integers, slices, or strings")

    def __repr__(self) -> str:
        return f"TursoRow({dict(zip(self._cols, self._vals))!r})"


class TursoCursor:
    def __init__(self, rows: list[TursoRow], rowcount: int, lastrowid: int | None):
        self._rows = rows
        self._pos = 0
        self.rowcount = rowcount
        self.lastrowid = lastrowid

    async def fetchone(self) -> TursoRow | None:
        if self._pos >= len(self._rows):
            return None
        row = self._rows[self._pos]
        self._pos += 1
        return row

    async def fetchall(self) -> list[TursoRow]:
        rest = self._rows[self._pos :]
        self._pos = len(self._rows)
        return list(rest)

    async def fetchmany(self, size: int = 1) -> list[TursoRow]:
        end = min(len(self._rows), self._pos + max(0, size))
        chunk = self._rows[self._pos : end]
        self._pos = end
        return list(chunk)

    async def close(self) -> None:
        return None

    async def __aenter__(self) -> TursoCursor:
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()


async def _get_http_session() -> aiohttp.ClientSession:
    loop = asyncio.get_running_loop()
    sess = _LOOP_SESSIONS.get(loop)
    if sess is None or sess.closed:
        timeout = aiohttp.ClientTimeout(total=20, sock_connect=5, sock_read=15)
        sess = aiohttp.ClientSession(timeout=timeout)
        _LOOP_SESSIONS[loop] = sess
    return sess


class TursoConnection:
    """Async SQLite connection backed by Turso Hrana v2 HTTP pipeline API."""

    is_remote = True

    def __init__(self, base_url: str, auth_token: str):
        self._base_url = normalize_turso_url(base_url)
        self._sticky_url = self._base_url
        self._auth_token = auth_token.strip()
        self._baton: str | None = None
        self._in_tx = False
        self._closed = False
        self.row_factory: Any = None

    async def __aenter__(self) -> TursoConnection:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()

    @staticmethod
    def _build_stmt(sql: str, parameters: Any = None) -> dict[str, Any]:
        stmt: dict[str, Any] = {"sql": sql}
        if parameters is not None:
            if isinstance(parameters, dict):
                stmt["named_args"] = [
                    {"name": str(k).lstrip(":@$"), "value": _encode_arg(v)}
                    for k, v in parameters.items()
                ]
            else:
                args = list(parameters)
                if args:
                    stmt["args"] = [_encode_arg(v) for v in args]
        return stmt

    async def _pipeline(self, requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if self._closed:
            raise sqlite3.ProgrammingError("Cannot operate on a closed database.")
        session = await _get_http_session()
        url = f"{self._sticky_url}/v2/pipeline"
        payload: dict[str, Any] = {"baton": self._baton, "requests": requests}
        headers = {
            "Authorization": f"Bearer {self._auth_token}",
            "Content-Type": "application/json",
        }
        max_attempts = 2 if self._baton is None else 1
        data = None
        for attempt in range(max_attempts):
            try:
                async with session.post(url, json=payload, headers=headers) as resp:
                    if resp.status >= 400:
                        body_txt = await resp.text()
                        raise sqlite3.OperationalError(f"Turso HTTP {resp.status}: {body_txt[:300]}")
                    data = await resp.json(content_type=None)
                break
            except (aiohttp.ServerDisconnectedError, aiohttp.ClientOSError):
                if attempt + 1 >= max_attempts:
                    raise

        new_base = data.get("base_url")
        if isinstance(new_base, str) and new_base.strip():
            self._sticky_url = normalize_turso_url(new_base)

        has_close = any(r.get("type") == "close" for r in requests)
        self._baton = None if has_close else data.get("baton")
        if has_close:
            self._sticky_url = self._base_url

        results = data.get("results") or []
        for item in results:
            if item.get("type") == "error":
                err = item.get("error") or {}
                msg = str(err.get("message") or "Turso execution error")
                raise _map_sqlite_error(msg)
        return results

    @staticmethod
    def _parse_execute_result(item: dict[str, Any]) -> TursoCursor:
        res = ((item.get("response") or {}).get("result") or {})
        cols = [str(c.get("name") or f"col_{idx}") for idx, c in enumerate(res.get("cols") or [])]
        parsed_rows: list[TursoRow] = []
        for raw_row in res.get("rows") or []:
            vals = tuple(_decode_cell(cell) for cell in raw_row)
            parsed_rows.append(TursoRow(cols, vals))
        affected = int(res.get("affected_row_count") or 0)
        raw_last_id = res.get("last_insert_rowid")
        last_id = int(raw_last_id) if raw_last_id is not None else None
        return TursoCursor(parsed_rows, affected, last_id)

    async def execute(self, sql: str, parameters: Any = None) -> TursoCursor:
        clean_sql = str(sql or "").strip()
        if not clean_sql or _is_skipped_pragma(clean_sql):
            return TursoCursor([], 0, None)

        if _TX_OPEN_RE.match(clean_sql):
            if self._in_tx:
                return TursoCursor([], 0, None)
            await self._pipeline([{"type": "execute", "stmt": {"sql": clean_sql}}])
            self._in_tx = True
            return TursoCursor([], 0, None)

        if _TX_COMMIT_RE.match(clean_sql):
            await self.commit()
            return TursoCursor([], 0, None)

        if _TX_ROLLBACK_RE.match(clean_sql):
            await self.rollback()
            return TursoCursor([], 0, None)

        stmt = self._build_stmt(clean_sql, parameters)
        if not self._in_tx:
            if not _needs_implicit_tx(clean_sql):
                reqs = [{"type": "execute", "stmt": stmt}]
                if self._baton is None:
                    reqs.append({"type": "close"})
                results = await self._pipeline(reqs)
                return self._parse_execute_result(results[0])

            try:
                results = await self._pipeline(
                    [{"type": "execute", "stmt": {"sql": "BEGIN"}}, {"type": "execute", "stmt": stmt}]
                )
            except Exception:
                if self._baton is not None:
                    self._in_tx = True
                    await self.rollback()
                raise
            self._in_tx = True
            return self._parse_execute_result(results[1])

        results = await self._pipeline([{"type": "execute", "stmt": stmt}])
        return self._parse_execute_result(results[0])

    async def execute_fetchall(self, sql: str, parameters: Any = None) -> list[TursoRow]:
        cur = await self.execute(sql, parameters)
        return await cur.fetchall()

    async def executescript(self, script: str) -> None:
        stmts = [s for s in _split_sql_script(script) if not _is_skipped_pragma(s)]
        if not stmts:
            return
        reqs: list[dict[str, Any]] = [{"type": "execute", "stmt": {"sql": s}} for s in stmts]
        if not self._in_tx and self._baton is None:
            reqs.append({"type": "close"})
        await self._pipeline(reqs)

    async def commit(self) -> None:
        if self._closed or (not self._in_tx and self._baton is None):
            self._in_tx = False
            return
        reqs: list[dict[str, Any]] = []
        if self._in_tx:
            reqs.append({"type": "execute", "stmt": {"sql": "COMMIT"}})
        reqs.append({"type": "close"})
        try:
            await self._pipeline(reqs)
        finally:
            self._in_tx = False
            self._baton = None
            self._sticky_url = self._base_url

    async def rollback(self) -> None:
        if self._closed or (not self._in_tx and self._baton is None):
            self._in_tx = False
            return
        reqs: list[dict[str, Any]] = []
        if self._in_tx:
            reqs.append({"type": "execute", "stmt": {"sql": "ROLLBACK"}})
        reqs.append({"type": "close"})
        try:
            await self._pipeline(reqs)
        except Exception:
            pass
        finally:
            self._in_tx = False
            self._baton = None
            self._sticky_url = self._base_url

    async def close(self) -> None:
        if self._closed:
            return
        try:
            if self._in_tx:
                await self.rollback()
            elif self._baton is not None:
                await self._pipeline([{"type": "close"}])
        except Exception:
            pass
        finally:
            self._in_tx = False
            self._baton = None
            self._closed = True

    async def create_function(self, name: str, num_params: int, func: Any) -> None:
        # Remote Turso does not support Python scalar UDFs; callers handle search in Python.
        return None
