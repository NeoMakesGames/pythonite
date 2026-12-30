"""Makes the docs into one web page: site/index.html, with its pictures beside it.

    pip install markdown pygments
    python tools/make_site.py
"""
import html
import re
import shutil
from pathlib import Path

import markdown
from pygments.formatters import HtmlFormatter

ROOT = Path(__file__).parent.parent
DOCS, OUT = ROOT / "docs", ROOT / "site"
PAGES = [("Guide", sorted((DOCS / "guide").glob("*.md"))), ("Look things up", [DOCS / "cookbook.md", DOCS / "reference.md", DOCS / "advanced.md", DOCS / "from-java.md"])]


def slug(title):
    return re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")


def page_id(p: Path):
    return re.sub(r"^\d+-", "", p.stem)


def convert(p: Path) -> tuple[str, str]:
    text = re.sub(r"<!-- /?\w+ -->\n?", "", p.read_text(encoding="utf-8"))
    text = re.sub(r"^\|\s*\|\s*\|(\s*\|)?\s*$", lambda m: m[0].replace(" ", " &nbsp; "), text, flags=re.M)
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "codehilite", "sane_lists"], extension_configs={"codehilite": {"guess_lang": False, "css_class": "code"}})
    me = page_id(p)
    title = re.search(r"<h1>(.*?)</h1>", body)[1]
    body = re.sub(r"<h([1-4])>(.*?)</h\1>", lambda m: f'<h{m[1]} id="{me if m[1] == "1" else me + "--" + slug(html.unescape(re.sub("<.*?>", "", m[2])))}">{m[2]}</h{m[1]}>', body)

    def link(m):
        to = m[1]
        if to.startswith("http"):
            return f'href="{to}"'
        f, _, a = to.partition("#")
        t = page_id(Path(f)) if f else me
        return f'href="#{t}{"--" + a if a else ""}"'
    body = re.sub(r'href="([^"]+)"', link, body)
    body = re.sub(r'src="(?:\.\./)?images/', 'loading="lazy" src="images/', body)
    body = re.sub(r"<table>\s*<thead>\s*<tr>(?:\s*<th>(?:\s|&nbsp;)*</th>)+\s*</tr>\s*</thead>", "<table>", body)
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    return title, body


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#14171c);--ink:light-dark(#1c1f26,#e6e8ec);--soft:light-dark(#5a6070,#a0a7b5);--sky:light-dark(#b5d0ff,#1f3358);--line:light-dark(#dfe3ea,#2c323c);--code:light-dark(#f4f6fa,#1b2027);--ruby:light-dark(#c8102e,#ff6b81)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}html{scroll-padding-top:20px}
body{margin:0;background:var(--bg);color:var(--ink);font:16.5px/1.6 "Atkinson Hyperlegible",system-ui,sans-serif;overflow-x:clip}
h1,h2,h3{font-family:"Pixelify Sans","Atkinson Hyperlegible",sans-serif;font-weight:600;line-height:1.1;text-wrap:balance}
a{color:var(--ruby);text-underline-offset:3px}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid var(--ruby);outline-offset:2px}
code,pre{font-family:"JetBrains Mono",ui-monospace,monospace;font-size:.86em}code{background:var(--code);padding:.12em .35em;overflow-wrap:anywhere}
pre{overflow-x:auto;margin:0;padding:16px 18px}pre code{background:none;padding:0;overflow-wrap:normal;font-size:1em}
img{max-width:100%;height:auto;display:block;image-rendering:auto}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px}td,th{border-bottom:1px solid var(--line);padding:9px 14px 9px 0;text-align:left;vertical-align:top}td:first-child{min-width:9em}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
"""

HOME = """
<style>
.hero{background:var(--sky);display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);align-items:stretch}
.hero>div{padding:clamp(24px,5vw,72px);align-self:center}.hero h1{font-size:clamp(34px,5vw,52px);margin:0 0 16px}.hero p{font-size:19px;margin:0 0 22px;max-width:34em}
.hero img{width:100%;height:100%;min-height:260px;object-fit:cover}.hero pre{background:#1c1f26;color:#eef1f6;font-size:14.5px;margin-bottom:22px}
.go{display:inline-block;background:var(--ruby);color:light-dark(#fff,#14171c);padding:12px 20px;font-weight:700;text-decoration:none}
@media(max-width:820px){.hero{grid-template-columns:minmax(0,1fr)}.hero img{order:-1;max-height:300px}}
</style>
<section class="hero" id="home"><div><h1>Minecraft mods, written in Python</h1>
<p>Pythonite turns short Python files into normal Fabric mods. Make a wand in five lines, or change anything in the game.</p>
<pre>pip install pythonite
pythonite template "Magic Wands"
cd magic_wands
pythonite run</pre>
<a class="go" href="#first-mod">Make your first mod</a></div><img src="images/wand.png" alt="A player using a wand that calls lightning"></section>
"""

REST = """
<style>
.wrap{display:grid;grid-template-columns:250px minmax(0,1fr);max-width:1240px;margin:auto;gap:48px;padding:0 20px}
nav{position:sticky;top:0;align-self:start;max-height:100vh;overflow-y:auto;padding:28px 0}nav b{display:block;font-family:"Pixelify Sans",sans-serif;font-size:19px;margin:18px 0 6px}
nav a{display:block;padding:5px 10px;color:var(--ink);text-decoration:none}nav a:hover{background:var(--code)}nav a[aria-current]{background:var(--sky);font-weight:700}
#q{width:100%;font:inherit;font-size:16px;padding:10px 12px;border:2px solid var(--ink);background:var(--bg);color:var(--ink);border-radius:0}#hits a{font-size:15px}#hits small{color:var(--soft)}
#jump{display:none;width:100%;font:inherit;font-size:16px;padding:11px;margin-top:10px;background:var(--bg);color:var(--ink);border:2px solid var(--ink)}
main{padding:28px 0 90px;max-width:800px}article[hidden]{display:none}article h1{font-size:clamp(32px,4vw,44px);margin:0 0 20px}article h2{font-size:28px;margin:48px 0 12px}article h3{font-size:22px;margin:34px 0 8px}
article img{margin:22px 0;width:100%}.code{position:relative;background:var(--code);margin:18px 0}.code pre{padding-top:46px}.code button{position:absolute;top:8px;left:12px;font:600 13px "Atkinson Hyperlegible",sans-serif;padding:6px 10px;border:1px solid var(--line);background:var(--bg);color:var(--ink);cursor:pointer}
article>pre{background:var(--code);margin:18px 0}li{margin:5px 0}.next{border-top:4px solid var(--sky);margin-top:52px;padding-top:18px;font-size:19px}
@media(max-width:820px){.wrap{grid-template-columns:minmax(0,1fr);gap:0}nav{position:static;max-height:none;padding:20px 0 0}nav .list{display:none}#jump{display:block}}
</style>
"""

SCRIPT = """
<script>{
const $=(s,r=document)=>[...r.querySelectorAll(s)],arts=$('article'),nav=$('nav .list a'),jump=document.getElementById('jump'),q=document.getElementById('q'),hits=document.getElementById('hits'),hero=document.getElementById('home');
const show=()=>{let h=decodeURIComponent(location.hash.slice(1)),el=h&&h!=='home'&&document.getElementById(h),a=el?el.closest('article'):arts[0];
 hero.hidden=!!el&&a!==arts[0];hero.style.display=hero.hidden?'none':'';arts.forEach(x=>x.hidden=x!==a);
 nav.forEach(x=>x.hash==='#'+a.dataset.id?x.setAttribute('aria-current','page'):x.removeAttribute('aria-current'));jump.value=a.dataset.id;
 if(el)el.scrollIntoView();else scrollTo(0,0)};
addEventListener('hashchange',show);jump.onchange=()=>location.hash=jump.value;
$('.code').forEach(c=>{const b=document.createElement('button');b.textContent='Copy';b.onclick=()=>navigator.clipboard.writeText(c.querySelector('pre').innerText).then(()=>{b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1500)},()=>{b.textContent='Select it by hand'});c.append(b)});
const parts=[];arts.forEach(a=>{let cur=null;[...a.children].forEach(e=>{if(/^H[1-4]$/.test(e.tagName)){cur={id:e.id,title:e.textContent,page:a.querySelector('h1').textContent,text:''};parts.push(cur)}else if(cur)cur.text+=' '+e.textContent.toLowerCase()})});
q.oninput=()=>{const w=q.value.trim().toLowerCase();hits.textContent='';if(w.length<2)return;
 const found=parts.map(p=>[p.title.toLowerCase().includes(w)?0:p.text.includes(w)?1:2,p]).filter(x=>x[0]<2).sort((a,b)=>a[0]-b[0]).slice(0,12);
 for(const[,p]of found){const a=document.createElement('a'),s=document.createElement('small');a.href='#'+p.id;a.textContent=p.title;if(p.title!==p.page){s.textContent=' in '+p.page;a.append(s)}hits.append(a)}
 if(!found.length)hits.textContent='Nothing found. Try another word.'};
hits.onclick=()=>{q.value='';setTimeout(()=>hits.textContent='')};show();
}</script>
"""


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(DOCS / "images", OUT / "images")
    nav, arts, opts = "", "", ""
    for group, files in PAGES:
        nav += f"<b>{group}</b>"
        opts += f'<optgroup label="{group}">'
        for f in files:
            title, body = convert(f)
            body = re.sub(r"<p>(Next: .*?)</p>\s*$", r'<p class="next">\1</p>', body)
            nav += f'<a href="#{page_id(f)}">{title}</a>'
            opts += f'<option value="{page_id(f)}">{html.escape(re.sub("<.*?>", "", title))}</option>'
            arts += f'<article data-id="{page_id(f)}"{"" if not arts else " hidden"}>{body}</article>\n'
        opts += "</optgroup>"
    light, dark = (HtmlFormatter(style=s).get_style_defs(".code") for s in ("friendly", "github-dark"))
    clean = lambda css, pre: "\n".join(f"{pre} {l}" if pre else l for l in css.splitlines() if l.startswith(".code .") and ".err" not in l)
    colors = clean(light, "") + "\n@media(prefers-color-scheme:dark){" + clean(dark, ":root:not([data-theme=light])") + "}\n" + clean(dark, ":root[data-theme=dark]")
    colors = colors.replace("background-color: #0D1117", "")
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Pythonite docs</title>
<meta name="claude:search" content="Documentation for Pythonite, a tool for writing Minecraft Fabric mods in Python. It has a 14-chapter guide that starts from zero, a cookbook, a reference of every option and helper, and advanced examples. A searchable manual with screenshots and code to copy.">
<meta name="viewport" content="width=device-width"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=JetBrains+Mono&family=Pixelify+Sans:wght@600&display=swap">
<style>{CSS}{colors}</style></head><body>{HOME}{REST}
<div class="wrap"><nav aria-label="Pages"><input id="q" type="search" placeholder="Search the docs" aria-label="Search the docs"><div id="hits"></div><select id="jump" aria-label="Go to page">{opts}</select><div class="list">{nav}</div></nav>
<main>{arts}</main></div>{SCRIPT}</body></html>"""
    (OUT / "index.html").write_text(page, encoding="utf-8")
    ids = set(re.findall(r' id="([^"]+)"', page))
    broken = sorted({h for h in re.findall(r'href="#([^"]+)"', page) if html.unescape(h) not in ids})
    assert not broken, f"links that go nowhere: {broken}"
    print(OUT / "index.html", len(page) // 1000, "KB")


main()
