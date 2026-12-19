"""Only copy browser assets to the public deployment."""
import os
from pathlib import Path

root = Path(__file__).resolve().parent
out = root / 'public'
out.mkdir(exist_ok=True)
for name in ('index.html', 'style.css', 'app.js'):
    data = (root / name).read_text(encoding='utf8')
    if name == 'app.js':
        if os.getenv('PRIVATE_PRACTICE') == '1':
            data = data.replace('// Private controls', (root/'safeguards.js').read_text(encoding='utf8'))
        assert data.count("fetch('/api',") == 1
        data = data.replace("fetch('/api',", "fetch('/api/shop',")
    if name == 'index.html':
        if os.getenv('PRIVATE_PRACTICE') == '1':
            from install_app import build
            build(out)
            data = data.replace('<title>', '<link rel="manifest" href="/app.webmanifest"><link rel="apple-touch-icon" href="/ledger-180.png"><meta name="theme-color" content="#103f35"><title>')
            data = data.replace('<html ', '<html data-private ').replace('Traders</b>', 'Traders · Private practice</b>')
            if os.getenv('SECURITY_V2') == '1':
                data = data.replace('<html data-private ', '<html data-private data-secure ')
            data = data.replace('<main>', '<aside>Learning only · Fictional entries are saved and shared between accounts.</aside><main>')
        elif os.getenv('ARSALAN_LEARNING') == '1':
            data = data.replace('<html ', '<html data-practice ').replace('Traders</b>', 'Traders · Practice</b>')
            data = data.replace('<main>', '<aside>Learning demo · Use fictional data only. Entries last for this tab. Reset anytime.</aside><main>')
        else:
            data = data.replace('Traders</b>', 'Traders · Online trial</b>')
    if name == 'style.css':
        data += '\naside{background:#fff1c9;color:#573f10;padding:12px 5%;text-align:center;font-weight:600}\n'
    (out / name).write_text(data, encoding='utf8')

from scan_secrets import check_files
check_files([*out.glob('*.*'),*root.glob('*.py'),*root.glob('api/*.py'),*root.glob('*.js')])
