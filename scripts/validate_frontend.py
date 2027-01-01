from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import struct
import tempfile

class InlineScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_script = False
        self.external = False
        self.parts = []
        self.current = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.in_script = True
            self.external = any(k == "src" for k, _ in attrs)
            self.current = []

    def handle_data(self, data):
        if self.in_script and not self.external:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.in_script:
            if not self.external:
                self.parts.append("".join(self.current))
            self.in_script = False
            self.external = False

html = Path("index.html").read_text(encoding="utf-8")
parser = InlineScripts()
parser.feed(html)
if not parser.parts:
    raise SystemExit("No inline JavaScript found in index.html")
with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as tmp:
    tmp.write("\n".join(parser.parts))
    tmp.flush()
    subprocess.run(["node", "--check", tmp.name], check=True)
subprocess.run(["node", "--check", "sw.js"], check=True)

manifest = json.loads(Path("manifest.json").read_text(encoding="utf-8"))
for required in ("name", "short_name", "start_url", "display", "icons"):
    if required not in manifest:
        raise SystemExit(f"Manifest is missing required field: {required}")
if manifest["display"] != "standalone":
    raise SystemExit("Manifest display must be standalone for app-like installation")

icon_sizes = {"192x192": (192, 192), "512x512": (512, 512)}
icons = {icon.get("sizes"): icon for icon in manifest["icons"] if icon.get("type") == "image/png"}
for size, dimensions in icon_sizes.items():
    icon = icons.get(size)
    if not icon:
        raise SystemExit(f"Manifest is missing PNG icon: {size}")
    icon_path = Path(icon["src"].lstrip("/"))
    if not icon_path.is_file():
        raise SystemExit(f"Manifest icon file does not exist: {icon_path}")
    data = icon_path.read_bytes()
    if not data.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])):
        raise SystemExit(f"Invalid PNG signature: {icon_path}")
    actual_dimensions = struct.unpack(">II", data[16:24])
    if actual_dimensions != dimensions:
        raise SystemExit(f"Wrong dimensions for {icon_path}: {actual_dimensions}")

if not Path("icon.svg").is_file():
    raise SystemExit("SVG fallback icon is missing")

print("Frontend JavaScript, service worker, PWA manifest, and PNG icons validated")
