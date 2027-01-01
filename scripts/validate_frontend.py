from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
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
json.loads(Path("manifest.json").read_text(encoding="utf-8"))
print("Frontend JavaScript, service worker, and web manifest validation OK")
