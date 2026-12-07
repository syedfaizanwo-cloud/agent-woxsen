"""Package the static Next.js export so presenters only need Python."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
export = root / "out"
if not (export / "index.html").is_file():
    raise SystemExit("Run npm run build first")
with ZipFile(root / "console.zip", "w", ZIP_DEFLATED, compresslevel=9) as bundle:
    for path in sorted(export.rglob("*")):
        if path.is_file():
            bundle.write(path, path.relative_to(export))
