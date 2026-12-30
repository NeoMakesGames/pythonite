import re
import sys

import pytest
from docs_code import DOCS, mods, pages

ALL = [(p, i) for p in pages() for i in range(len(mods(p)))]


@pytest.mark.parametrize("page, i", ALL, ids=[f"{p.stem}-{i}" for p, i in ALL])
def test_example_compiles(page, i, make, mc):
    make({"src/main.py": mods(page)[i]}, mc=mc)


def test_reference_is_up_to_date(tc):
    sys.path.insert(0, str(DOCS.parent / "tools"))
    from make_reference import fill
    text = (DOCS / "reference.md").read_text(encoding="utf-8")
    assert fill(text, tc.index) == text, "run tools/make_reference.py"


def anchor(title):
    return re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")


def test_links_work():
    for p in [DOCS.parent / "README.md", *DOCS.rglob("*.md")]:
        text = p.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)\s]+)\)", re.sub(r"```.*?```", "", text, flags=re.S)):
            if target.startswith("http"):
                continue
            f, _, a = target.partition("#")
            q = (p.parent / f).resolve() if f else p
            assert q.exists(), f"{p.name}: {target}"
            if a:
                assert a in {anchor(t) for t in re.findall(r"^#+ (.*)$", q.read_text(encoding="utf-8"), re.M)}, f"{p.name}: {target}"
