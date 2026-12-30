"""Makes the docs into one PDF, for people who get Pythonite as a file: python tools/make_pdf.py OUT.pdf [folder with @fontsource fonts]"""
import base64
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader

ROOT = Path(__file__).parent.parent
site = {"__file__": str(ROOT / "tools/make_site.py")}
exec((ROOT / "tools/make_site.py").read_text(encoding="utf-8").rsplit("\nmain()", 1)[0], site)
version = re.search(r'__version__ = "(.*?)"', (ROOT / "src/pythonite/__init__.py").read_text())[1]
WHEEL = f"pythonite-{version}-py3-none-any.whl"

CSS = """
@page{size:A4;margin:18mm 18mm 20mm}
*{box-sizing:border-box}body{margin:0;font:10.5pt/1.5 "Atkinson Hyperlegible",sans-serif;color:#1c1f26;-webkit-print-color-adjust:exact}
h1,h2,h3{font-family:"Pixelify Sans",sans-serif;font-weight:600;font-variant-ligatures:none;line-height:1.15;break-after:avoid}h1{font-size:25pt;margin:0 0 12pt}h2{font-size:16pt;margin:20pt 0 6pt}h3{font-size:12.5pt;margin:14pt 0 4pt}
article,.toc{break-before:page}p{margin:7pt 0;orphans:3;widows:3}li{margin:2pt 0}a{color:#c8102e}
code,pre{font-family:"JetBrains Mono",monospace;font-size:8.8pt;font-variant-ligatures:none}code{background:#f1f3f7;padding:1pt 3pt;overflow-wrap:anywhere}
pre{background:#f1f3f7;margin:8pt 0;padding:8pt 10pt;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.4;break-inside:avoid}pre.long{break-inside:auto}pre code{background:none;padding:0;font-size:1em}.code pre{margin:8pt 0}
img{display:block;width:100%;max-height:78mm;object-fit:contain;object-position:left;margin:10pt 0;break-inside:avoid}
table{border-collapse:collapse;width:100%;font-size:9.5pt;margin:8pt 0}td,th{border-bottom:.6pt solid #cfd5df;padding:4pt 8pt 4pt 0;text-align:left;vertical-align:top}tr{break-inside:avoid}td:first-child{min-width:34mm}
.cover img{max-height:none;margin:0 0 14mm}.cover h1{font-size:34pt}.cover p{font-size:12pt}.cover pre{font-size:10pt}.cover .v{color:#5a6070}
.toc a{display:flex;color:#1c1f26;text-decoration:none;padding:3.5pt 0;border-bottom:.6pt solid #dfe3ea}.toc a span:first-child{flex:1}.toc h2{font-size:14pt}
"""


def fonts(folder):
    out = ""
    for fam, pkg, ws in (("Atkinson Hyperlegible", "atkinson-hyperlegible", (400, 700)), ("JetBrains Mono", "jetbrains-mono", (400,)), ("Pixelify Sans", "pixelify-sans", (600,))):
        for w in ws:
            f = Path(folder) / f"node_modules/@fontsource/{pkg}/files/{pkg}-latin-{w}-normal.woff2"
            out += f'@font-face{{font-family:"{fam}";font-weight:{w};src:url(data:font/woff2;base64,{base64.b64encode(f.read_bytes()).decode()})}}'
    return out


def page(numbers, font):
    arts, toc = "", ""
    for group, files in site["PAGES"]:
        toc += f"<h2>{group}</h2>"
        for f in files:
            title, body = site["convert"](f)
            if f.stem == "01-first-mod":        # this copy travels with the wheel
                for a, b in (("pip install pythonite\n", f"pip install {WHEEL}\n"), ("You need Python 3.11 or newer. In a terminal:", "You need Python 3.11 or newer. Open a terminal in the folder where you unzipped the files:")):
                    assert a in body, a
                    body = body.replace(a, b)
                body, n = re.subn(r"<p>If you got Pythonite as a file.*?</p>\s*", "", body)
                assert n == 1
            body = re.sub(r"<p>Next: .*?</p>\s*$", "", body).replace('loading="lazy" ', "")
            body = re.sub(r"<pre>(.*?)</pre>", lambda m: m[0].replace("<pre>", '<pre class="long">', 1) if m[1].count("\n") > 32 else m[0], body, flags=re.S)
            i = site["page_id"](f)
            toc += f'<a href="#{i}"><span>{title}</span><span>{numbers.get(re.sub("<.*?>", "", title), "")}</span></a>'
            arts += f"<article>{body}</article>"
    colors = "\n".join(x for x in site["HtmlFormatter"](style="friendly").get_style_defs(".code").splitlines() if x.startswith(".code .") and ".err" not in x)
    cover = f"""<section class="cover"><img src="images/wand.png" alt="A player using a wand that calls lightning"><h1>Pythonite</h1>
<p>Make Minecraft mods in Python. This is the whole guide, from your first wand to anything in the game.</p>
<h2>Try it</h2><p>You need Python 3.11 or newer. Open a terminal in the folder where you unzipped the files:</p>
<pre>pip install {WHEEL}
pythonite template "Magic Wands"
cd magic_wands
pythonite run</pre><p>The first run downloads Minecraft and Fabric, so it takes a few minutes. If the terminal can't find <code>pythonite</code>, write <code>python -m pythonite</code> instead. Then go on with <a href="#first-mod">Your first mod</a>.</p><p class="v">Version {version}. For Minecraft 26.1 to 26.4, with Fabric.</p></section>"""
    return f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Pythonite guide</title><style>{font}{CSS}{colors}</style></head><body>{cover}<section class="toc"><h1>Contents</h1>{toc}</section>{arts}</body></html>'


def main(out, folder):
    tmp = ROOT / "docs/_print.html"
    foot = '<div style="width:100%;font:8pt sans-serif;color:#5a6070;padding:0 18mm;text-align:right"><span class="pageNumber"></span></div>'
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            numbers, font = {}, fonts(folder)
            for _ in range(2):
                tmp.write_text(page(numbers, font), encoding="utf-8")
                t = b.new_page()
                t.goto(tmp.as_uri())
                t.evaluate("document.fonts.ready")
                t.pdf(path=out, prefer_css_page_size=True, print_background=True, display_header_footer=True, header_template="<span></span>", footer_template=foot, outline=True, tagged=True)
                r = PdfReader(out)
                numbers = {x.title: r.get_destination_page_number(x) + 1 for x in r.outline if not isinstance(x, list)}
    finally:
        tmp.unlink(missing_ok=True)
    print(out, len(r.pages), "pages", numbers)


main(sys.argv[1], sys.argv[2])
