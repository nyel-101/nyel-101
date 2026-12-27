"""Platane's SVG has a transparent canvas. Match both GitHub themes."""
from pathlib import Path
from xml.etree import ElementTree

path = Path("dist/github-contribution-grid-snake-dark.svg")
svg = path.read_text(encoding="utf-8")
root = ElementTree.fromstring(svg)
x, y, w, h = map(int, root.attrib["viewBox"].split())
if "@keyframes" not in svg or root.tag != "{http://www.w3.org/2000/svg}svg":
    raise ValueError("Expected an animated SVG")
if 'id="obsidian"' not in svg:
    canvas = (f'<rect id="obsidian" x="{x}" y="{y}" width="{w}" height="{h}" fill="#0a0a0a"/>'
              '<style>@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>')
    svg = svg.replace("</desc>", "</desc>" + canvas, 1)
    if 'id="obsidian"' not in svg:
        raise ValueError("Unexpected snake markup")
    ElementTree.fromstring(svg)
    path.write_text(svg + "\n", encoding="utf-8")
