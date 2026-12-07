"""本地构建 OneDragon 插件发布压缩包（不依赖 GitHub Actions）。"""
from __future__ import annotations

import hashlib
import json
import pathlib
import zipfile


def main() -> None:
    root = pathlib.Path(__file__).resolve().parent.parent
    src = root / 'auction_advisor'
    meta = json.loads((src / 'plugin.json').read_text(encoding='utf-8'))
    version = meta['version']
    dist_dir = root / 'dist'
    dist_dir.mkdir(exist_ok=True)
    zip_path = dist_dir / f'auction_advisor-{version}.zip'

    files = sorted(
        p for p in src.rglob('*')
        if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'
    )
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for f in files:
            zf.write(f, arcname=f.relative_to(root).as_posix())

    sha256 = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    print(f'Built: {zip_path} ({zip_path.stat().st_size:,} bytes, {len(files)} files)')
    print(f'SHA256: {sha256}')


if __name__ == '__main__':
    main()
