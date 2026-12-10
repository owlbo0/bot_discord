"""Create an online, consistent copy of the bot database (never overwrite)."""
import argparse
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=root / 'db.sqlite')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    folder = root / 'backups'
    folder.mkdir(exist_ok=True)
    target = folder / f'{source.stem}-before-growth-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite'
    target.touch(exist_ok=False)
    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as src, \
         closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
        if dst.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise RuntimeError(f'Integrity check failed: {target}')
    print(target)


if __name__ == '__main__':
    main()
