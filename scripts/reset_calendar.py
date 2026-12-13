"""Back up and clear Calendar schedules without touching habit progress.

Run python scripts/reset_calendar.py --apply for an intentional Calendar reset.
"""
import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
CALENDAR_TABLES = ('user_busy_schedule', 'busy_date_overrides')


def reset_calendar(database: Path, backup_dir: Path):
    database = database.resolve(strict=True)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).strftime('%Y%m%d-%H%M%S-%f')
    backup_path = backup_dir / f'calendar-before-reset-{stamp}.sqlite'
    with closing(sqlite3.connect(database, timeout=15)) as db:
        with closing(sqlite3.connect(backup_path)) as backup:
            db.backup(backup)
            if backup.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise RuntimeError('Backup failed integrity check; no schedules were removed.')
        db.execute('BEGIN IMMEDIATE')
        tables = [row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ) if row[0] not in (*CALENDAR_TABLES, 'server_settings')]

        def fingerprint(table):
            quoted = '"' + table.replace('"', '""') + '"'
            return hashlib.sha256(repr(list(db.execute(f'SELECT * FROM {quoted} ORDER BY rowid'))).encode()).hexdigest()

        protected = {table: fingerprint(table) for table in tables}
        removed = {table: db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] for table in CALENDAR_TABLES}
        for table in CALENDAR_TABLES:
            db.execute(f'DELETE FROM {table}')
        db.execute(
            "INSERT INTO server_settings(guild_id,setting_key,setting_value,updated_at) VALUES('0',?,?,CURRENT_TIMESTAMP) "
            "ON CONFLICT(guild_id,setting_key) DO UPDATE SET setting_value=excluded.setting_value, updated_at=CURRENT_TIMESTAMP",
            ('calendar_auto_sync_enabled', '0'),
        )
        if protected != {table: fingerprint(table) for table in tables}:
            raise RuntimeError('Non-calendar data changed; reset rolled back.')
        db.commit()
    return {'backup': str(backup_path), 'removed': removed, 'protected_tables_unchanged': tables, 'calendar_auto_sync_enabled': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Back up and clear Calendar schedules')
    args = parser.parse_args()
    if not args.apply:
        parser.error('Pass --apply to confirm clearing Calendar schedules; habit progress is preserved.')
    print(json.dumps(reset_calendar(ROOT / 'db.sqlite', ROOT / 'backups'), ensure_ascii=False, indent=2))
