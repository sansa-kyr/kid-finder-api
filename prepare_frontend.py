"""Create a deployment copy without storing the Maps browser key in Git."""
import os
import shutil
from pathlib import Path
from urllib.parse import quote
from dotenv import load_dotenv

root = Path(__file__).resolve().parent
load_dotenv(root / ".env")
key = os.environ.get("GOOGLE_MAPS_BROWSER_KEY", "").strip()
if not key:
    raise SystemExit("Set GOOGLE_MAPS_BROWSER_KEY in the environment or .env.")
src = root / "frontend"
dist = root / "dist"
shutil.copytree(src, dist, dirs_exist_ok=True)
for path in dist.rglob("*.html"):
    content = path.read_text(encoding="utf-8")
    path.write_text(content.replace("__GOOGLE_MAPS_BROWSER_KEY__", quote(key, safe="")), encoding="utf-8")
print("Built dist/. Deploy its contents to the authorised Naru site. Never commit dist/.")
