"""Makes notes/parchment.txt and notes/fabric.txt out of the source of those projects.

    git clone --depth 1 https://github.com/ParchmentMC/Parchment
    git clone --depth 1 -b 26.4.1 https://github.com/FabricMC/fabric
    python tools/make_notes.py Parchment fabric
"""
import html
import re
import sys
from pathlib import Path

from pythonite.helpers import snake
from pythonite.index import Index
from pythonite.project import KNOWN, LOADER
from pythonite.toolchain import Toolchain

OUT = Path(__file__).parent.parent / "src/pythonite/notes"
ENGLISH = re.compile(r"\b(the|a|an|is|are|to|of|if|this|that|when|for|in|and|or|be|it|by|with|from)\b", re.I)


def python(name: str) -> str:
    """Java names inside a text, as you write them in Python."""
    c, h, m = name.partition("#")
    m = re.sub(r"\(.*", "", m)
    return ".".join(filter(None, (c.rsplit(".", 1)[-1] if c and c[0].islower() else c, snake(m) if m else ""))) or name


def clean(t: str) -> tuple[str, dict]:
    """Javadoc -> (text, parameters)"""
    t = re.sub(r"\{@return\s+((?:\{[^}]*\}|[^{}])*)\}", r"Returns \1.", t)
    t = re.sub(r"\{@(?:link|linkplain|see)\s+([^\s}(]+(?:\([^)]*\))?)(?:\s+([^}]+))?\}", lambda m: m[2] or python(m[1]), t)
    t = re.sub(r"\{@(?:code|literal)\s+([^}]*)\}", r"\1", t)
    t = re.sub(r"@param\s+<\w+>[^@]*", "", t)
    t = re.split(r"<pre>|```|\{@snippet|<h2>|<ul>|<ol>", t)[0]
    t = re.sub(r"</?(?:p|br|li)\s*/?>", " \n ", t)
    t = html.unescape(re.sub(r"</?\w+[^>]*>", "", t)).replace("\\", "/")
    main, *tags = re.split(r"(?:^|\s)@(?=(?:param|return|see|throws|since|deprecated|apiNote|implNote|author|exception|implSpec|serial)\b)", t)
    params, ret = {}, ""
    line = lambda x: re.sub(r"\s+", " ", x).strip()
    for g in tags:
        if g.startswith("param "):
            _, n, *rest = g.split(None, 2)
            if rest and n[0] != "<":
                params[snake(n)] = line(rest[0])
        elif g.startswith("return "):
            ret = line(g[7:])
    line = lambda x, f=line: pythonic(f(x))
    params, ret = {k: pythonic(v) for k, v in params.items()}, pythonic(ret)
    paras = [line(x) for x in main.split(" \n ")]
    main = " ".join(x for x in paras if x)
    if len(main) > 420:         # the first sentences are enough
        main = re.match(r"(.{80,420}?(?<!e\.g)(?<!i\.e)[.!?])(?:\s|$)|(.{400}\S*)", main)[0].strip()
    if ret:
        main += (" " if main else "") + f"Returns {ret[:1].lower() + ret[1:] if ret[1:2].islower() else ret}"
    main = re.sub(r"^\.\s*", "", main)
    return main + "." * bool(main and main[-1] not in ".!?:"), {k: v for k, v in params.items() if v}


def pythonic(t: str) -> str:
    t = re.sub(r"\bnull\b", "None", re.sub(r"\b(true|false)\b", lambda m: m[0].capitalize(), t))
    t = re.sub(r"\bResourceLocation", "Identifier", re.sub(r"\bEntityAIBase\b", "goal", re.sub(r"\bitem ?[Ss]tack\b", "item stack", t)))
    return re.sub(r"(?<![\w.])[a-z]+(?:[A-Z][a-z]+)+\b", lambda m: snake(m[0]), t)


def says_more(name: str, text: str) -> bool:
    """A parameter's text is worth showing if it has more than the parameter's name."""
    said = {w.rstrip("s") for w in re.findall(r"[a-z]+", text.lower())} - {w.rstrip("s") for w in name.split("_")} - set("a an the of to thi current instance object".split())
    return len(said) > 1


def useful(name: str, text: str) -> bool:
    """Not only the name again, and not from a time when things had other names."""
    if re.search(r"NetHandler|posX|posY|motionX|TileEntity|TODO|FIXME|not sure|\?\?|func_|field_|EntityPlayer|\bMCP\b|WorldServer|IBlockState|GuiScreen", text):
        return False
    said = {w.rstrip("s") for w in re.findall(r"[a-z]+", text.lower())} - {w.rstrip("s") for w in snake(name).split("_")} - set("return get set a an the of this thi i is it to value for".split())
    return len(said) > 1 and bool(ENGLISH.search(text))


def parchment(root: Path) -> dict:
    out = {}
    for f in sorted((root / "data").rglob("*.mapping")):
        st = []
        for l in f.read_text(encoding="utf-8").splitlines():
            d, w = len(l) - len(l.lstrip("\t")), l.strip().split(" ")
            st = st[:d]
            if w[0] == "CLASS":
                st.append((st[-1][0] + "$" + w[1] if st else w[1], "", "", ""))
            elif w[0] in ("METHOD", "FIELD"):
                st.append((st[-1][0], w[1], w[-1] if w[0] == "METHOD" else "", ""))
            elif w[0] == "ARG":
                st.append((*st[-1][:3], w[2] if len(w) > 2 else ""))
            elif w[0] == "COMMENT" and st:
                out.setdefault(st[-1], []).append(l.strip()[8:])
    return {k: "\n".join(v) for k, v in out.items()}


def fabric(root: Path) -> dict:
    """The comments of the public classes, methods and fields in Java files."""
    out = {}
    word = r"(?:public|protected|private|static|final|abstract|default|sealed|non-sealed|synchronized)\s+"
    token = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*.*?\*/|[{};]', re.S)
    for f in sorted(root.rglob("src/*/java/**/api/**/*.java")):
        t = f.read_text(encoding="utf-8")
        if "/testmod" in f.as_posix() or not (pk := re.search(r"^package ([\w.]+);", t, re.M)):
            continue
        stack, doc, start = [], None, 0       # stack: class name, or None for any other { }
        for m in token.finditer(t):
            x = m[0]
            if x.startswith("/**"):
                doc, start = x, m.end()
                continue
            if x not in "{};" :
                continue
            head = re.sub(r"/\*.*?\*/|//[^\n]*", "", t[start:m.start()], flags=re.S)
            head = re.sub(r"@\w[\w.]*(?:\((?:[^()]|\([^()]*\))*\))?\s*", "", head).strip()
            inside = [c for c in stack if c]
            level = len(stack) == len(inside)
            c = re.match(rf"(?:{word})*(?:class|interface|enum|record|@interface)\s+(\w+)", head)
            full = pk[1].replace(".", "/") + "/" + "$".join(inside + ([c[1]] if c else []))
            if x == "}":
                stack and stack.pop()
            elif level and doc and head:
                if c:
                    out[full, "", "", ""] = doc
                elif inside:
                    g = re.match(rf"(?:{word})*(?:<.*?>\s+)?[\w.<>\[\]?, &]+?\s+(\w+)\s*(\(|=|$)", head, re.S)
                    if g:
                        args = re.findall(r"(\w+)\s*(?:,|$)", re.sub(r"<[^<>]*>", "", re.sub(r"<[^<>]*>", "", head[g.end():].rsplit(")", 1)[0]))) if g[2] == "(" else None
                        out[full, g[1], "(" + ",".join(args) if args is not None else "", ""] = doc
            if x == "{":
                stack.append(c[1] if c else None)
            if x != "}" or True:
                doc, start = None, m.end()
    return {k: re.sub(r"(?m)^\s*/?\*+/?[ \t]?", "", v).removesuffix("*/").strip() for k, v in out.items()}


def write(name: str, found: dict, head: str, ixs: list):
    by = {}
    for (cls, member, desc, arg), text in found.items():
        have = [i for ix in ixs if (i := ix.get(cls))]
        if not have or member and not any(member in (i.methods if desc else i.fields) for i in have):
            continue
        text, params = clean(text)
        n = "init" if member == "<init>" else snake(member)
        e = by.setdefault(cls, {}).setdefault((n, desc), ["", {}])
        if arg:
            if says_more(arg, text):
                e[1][snake(arg)] = text
        else:
            if text and (name == "fabric" or useful(member or cls.rsplit("/", 1)[-1], text)):
                e[0] = text
            e[1].update({k: v for k, v in params.items() if says_more(k, v)})
    out, n = [head], 0
    for cls in sorted(by):
        rows = by[cls]
        about = rows.pop(("", ""), ["", {}])
        body, many = [], {}
        for (m, d), e in rows.items():
            many.setdefault(m, []).append((d, e))
        for m, es in many.items():
            for d, (text, params) in es:
                if not text and not params:
                    continue
                names = ""
                if len(es) > 1:         # say which form it is, by the names of its parameters
                    if d.startswith("(") and ")" not in d:
                        names = "(" + ", ".join(snake(a) for a in d[1:].split(",") if a) + ")"
                    else:
                        x = next((x for ix in ixs[::-1] if (i := ix.get(cls)) for x in i.methods.get(next((k for k in i.methods if snake(k) == m or k == "<init>" and m == "init"), ""), ()) if x.desc == d), None)
                        if not x:
                            continue
                        names = "(" + ", ".join(snake(a) for a in x.names) + ")"
                body.append(f"{m}{names}: {text}".rstrip())
                body += [f"  {k}: {v}" for k, v in params.items()]
                n += 1
        if about[0] or body:
            out += ["# " + cls.replace("/", ".").replace("$", ".") + (f": {about[0]}" if about[0] else ""), *body]
    (OUT / f"{name}.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(name, len(by), "classes", n, "members")


if __name__ == "__main__":
    ixs = [Toolchain(mc, LOADER, api).index for mc, api in KNOWN.items()]
    write("parchment", parchment(Path(sys.argv[1])), "## Descriptions of Minecraft from the Parchment project, parchmentmc.org, given to everyone under CC0 1.0. Shortened, with Python names. Made by tools/make_notes.py.", ixs)
    write("fabric", fabric(Path(sys.argv[2])), "## From the source of Fabric API, Copyright FabricMC, Apache License 2.0 (apache.org/licenses/LICENSE-2.0). Shortened, with Python names. Made by tools/make_notes.py.", ixs)
