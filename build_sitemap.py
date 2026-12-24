"""Generate crawlable edition sitemap from published static pages."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

DOMAIN = "https://push-dose-evidence.com/"
ROOT = Path(__file__).resolve().parent

def build(root=ROOT):
    paths = ["", "archive/", "browse/", "editorial/", "pdfs/", "trials/"]
    paths += [p.parent.relative_to(root).as_posix() + "/" for p in sorted((root / "issues").glob("*/index.html")) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.parent.name)]
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", ns)
    doc = ET.Element("{" + ns + "}urlset")
    for path in paths:
        if (root / path / "index.html").is_file():
            ET.SubElement(ET.SubElement(doc, "{" + ns + "}url"), "{" + ns + "}loc").text = DOMAIN + path
    ET.indent(doc, space="  ")
    (root / "sitemap.xml").write_bytes(ET.tostring(doc, encoding="utf-8", xml_declaration=True) + b"\n")

if __name__ == "__main__":
    build()
