"""Only copy browser assets to the public deployment."""
from pathlib import Path

root = Path(__file__).resolve().parent
out = root / 'public'
out.mkdir(exist_ok=True)
for name in ('index.html', 'style.css', 'app.js'):
    data = (root / name).read_text(encoding='utf8')
    if name == 'app.js':
        assert data.count("fetch('/api',") == 1
        data = data.replace("fetch('/api',", "fetch('/api/shop',")
    if name == 'index.html':
        data = data.replace('Traders</b>', 'Traders · Online trial</b>')
    (out / name).write_text(data, encoding='utf8')
