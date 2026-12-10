"""Run the additive migration twice on a temporary clone and compare legacy data."""
import argparse
import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from db.growth_schema import GROWTH_SCHEMA


def fingerprint(db, tables):
    result = {}
    for table in tables:
        name = '"'+table.replace('"','""')+'"'
        rows = db.execute('SELECT * FROM '+name)
        encoded = sorted(repr(row) for row in rows)
        result[table] = hashlib.sha256('\n'.join(encoded).encode()).digest()
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backup',type=Path)
    args=parser.parse_args()
    source=args.backup.resolve(strict=True)
    with TemporaryDirectory() as tmp, closing(sqlite3.connect(Path(tmp)/'verify.sqlite')) as test:
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src:
            src.backup(test)
        tables=[r[0] for r in test.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        old=fingerprint(test,tables)
        for _ in range(2):
            test.executescript(GROWTH_SCHEMA)
            assert fingerprint(test,tables)==old,'Legacy rows changed'
            assert test.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
        print(f'PASS: migration twice; {len(tables)} legacy tables unchanged; integrity_check ok; source untouched')


if __name__=='__main__':
    main()
