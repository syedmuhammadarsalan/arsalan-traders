"""Offline recovery from a trusted Arsalan Traders snapshot."""
from pathlib import Path
import sqlite3, sys, time
import server as s

def restore(path):
    path=Path(path).resolve(strict=True)
    if path==s.DB.resolve(): raise ValueError("Choose a backup file")
    s.HOME.mkdir(parents=True,exist_ok=True)
    source=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    try:
        check=sqlite3.connect(':memory:')
        check.executescript((s.ROOT/'schema.sql').read_text())
        for table, in check.execute("select name from sqlite_master where type='table'"):
            sql='pragma table_info('+table+')'
            if table=='sale_returns' and not source.execute(sql).fetchall():
                continue # v1 snapshot
            if source.execute(sql).fetchall()!=check.execute(sql).fetchall():
                raise ValueError('Incompatible backup')
        if source.execute('pragma integrity_check').fetchone()[0]!='ok' or source.execute('pragma foreign_key_check').fetchall():
            raise ValueError('Damaged backup')
        exists=s.DB.exists()
        dest=s.connect()
        try:
            if exists: s.snapshot(dest,'before-restore-'+str(time.time_ns()))
            source.backup(dest)
            dest.executescript((s.ROOT/'schema.sql').read_text())
        finally: dest.close()
    finally: source.close()

if __name__=='__main__':
    if len(sys.argv)!=2: sys.exit('Supply the path to a snapshot')
    if input('Close the shop server first. Type RESTORE to replace the active database: ')=='RESTORE':
        restore(sys.argv[1])
        print('Recovered',s.DB)
