"""Check local README links and SVG structure without fetching the view counter."""
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]


def require(ok, error):
    if not ok:
        raise ValueError(error)


class Readme(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = set()
        self.counter = 0
        self.anchor = None
        self.cards = set()

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        require(tag in {"p", "a", "picture", "source", "img", "strong", "em", "br"},
                f"Unexpected README element {tag}")
        if tag == "a":
            self.anchor = attr.get("href")
            require(self.anchor and self.anchor.startswith("https://"), "Expected HTTPS link")
        if tag not in ("img", "source"):
            return
        if tag == "img":
            require("alt" in attr, "Missing alternative text")
        src = attr["src" if tag == "img" else "srcset"]
        # jsDelivr mirrors these exact files from the published main branch.
        prefix = "https://cdn.jsdelivr.net/gh/nyel-101/nyel-101@main/"
        if src.startswith(prefix):
            src = src[len(prefix):]
        url = urlsplit(src)
        if url.netloc:
            query = parse_qs(url.query)
            require(url.scheme == "https" and url.netloc == "komarev.com" and
                    url.path == "/ghpvc/" and query.get("username") == ["nyel-101"] and
                    "base" not in query, f"Unexpected external image or counter offset in {src}")
            self.counter += 1
            return
        require(src.startswith(("assets/", "dist/")) and (ROOT / src).is_file(),
                f"Missing local file {src}")
        if src.startswith("assets/card-"):
            require(self.anchor, f"Unlinked project {src}")
            self.cards.add(self.anchor)
        self.files.add(src)

    def handle_endtag(self, tag):
        if tag == "a":
            self.anchor = None


def check_svg(name):
    source = (ROOT / name).read_text(encoding="utf-8")
    root = ET.fromstring(source)
    require(root.tag == "{http://www.w3.org/2000/svg}svg", f"{name} is not an SVG")
    box = [float(v) for v in root.attrib["viewBox"].split()]
    require(len(box) == 4 and min(box[2:]) > 0, f"Bad viewBox in {name}")
    ids = [node.get("id") for node in root.iter() if "id" in node.attrib]
    require(len(set(ids)) == len(ids), f"Duplicate ID in {name}")
    for node in root.iter():
        require(node.tag.split("}")[-1] not in ("script", "foreignObject", "image", "iframe"),
                f"Unexpected embedded content in {name}")
        for key, value in node.attrib.items():
            require(not key.lower().startswith("on"), f"Event handler in {name}")
            if key.endswith("href"):
                require(value.startswith("#") and value[1:] in ids, f"Bad SVG link in {name}")
    for url in re.findall(r'url\(([^)]+)\)', source):
        require(url.startswith("#") and url[1:] in ids, f"Missing paint server in {name}")
    require("@import" not in source and "@font-face" not in source, f"External CSS in {name}")


if __name__ == "__main__":
    reader = Readme()
    reader.feed((ROOT / "README.md").read_text(encoding="utf-8"))
    reader.close()
    require(len(reader.cards) == 4 and reader.counter == 1, "Expected four projects and one live counter")
    for filename in sorted(reader.files):
        check_svg(filename)
    print(f"Checked {len(reader.files)} local SVGs, four project anchors and one unmodified counter.")
