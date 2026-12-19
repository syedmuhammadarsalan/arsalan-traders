"""Fail closed on common key formats without displaying matched lines."""
import re
from pathlib import Path

PATTERNS = [
    rb'postgres(?:ql)?://[^\s/]+:[^\s/]+@',
    rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
    rb'(?:gh[pousr]_|github_pat_|npg_|vercel_blob_rw_|sk-(?:proj-)?|vcp_)[A-Za-z0-9_-]{16,}',
    rb'(?:AKIA|ASIA)[0-9A-Z]{16}|AIza[\w-]{35}',
    rb"""(?i)(?:api[_-]?key|client[_-]?secret|access[_-]?token|PRACTICE_MFA_KEY|DATABASE_URL)\s*[:=]\s*['"]?[\w/-]{20,}""",
]


def check_files(files):
    bad=[]
    for path in files:
        data=path.read_bytes()
        if (path.suffix.lower() in {'.pem','.key','.p12','.sqlite','.dump','.db','.atbk'}
            or path.name.startswith('.env') or any(re.search(p,data) for p in PATTERNS)):
            bad.append(str(path))
    if bad:
        raise SystemExit('Review possible credentials or private data in: '+', '.join(bad))


if __name__=='__main__':
    import subprocess
    files=subprocess.check_output(['git','ls-files','-z','--cached'],text=True).split('\0')
    check_files(Path(f) for f in files if f and Path(f).is_file() and not Path(f).is_symlink())
