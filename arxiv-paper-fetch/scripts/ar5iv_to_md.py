"""Convert an ar5iv HTML article to readable markdown, preserving LaTeX from alttext."""
import sys, re
from bs4 import BeautifulSoup, NavigableString, Tag

src, dst = sys.argv[1], sys.argv[2]
with open(src, encoding="utf-8") as f:
    soup = BeautifulSoup(f.read(), "html.parser")

art = soup.find("article") or soup.body

# Replace math elements with their LaTeX alttext
for m in art.find_all("math"):
    tex = m.get("alttext", "")
    display = m.get("display") == "block"
    repl = f"$$ {tex} $$" if display else f"${tex}$"
    m.replace_with(NavigableString(repl))

# Drop nav/footer/bibliography-links cruft
for sel in ["nav", "footer", ".ltx_page_footer", ".ltx_role_refnum"]:
    for e in art.select(sel):
        e.decompose()

out = []

def walk(el, depth=0):
    for child in el.children:
        if isinstance(child, NavigableString):
            continue
        if not isinstance(child, Tag):
            continue
        cls = " ".join(child.get("class", []))
        name = child.name
        if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(name[1])
            out.append("\n" + "#" * level + " " + child.get_text(" ", strip=True) + "\n")
        elif name == "table":
            # render tables as pipe rows
            for tr in child.find_all("tr"):
                cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
                out.append("| " + " | ".join(cells) + " |")
            out.append("")
        elif name == "figure" and "ltx_table" not in cls:
            cap = child.find("figcaption")
            if cap:
                out.append("\n[FIGURE] " + cap.get_text(" ", strip=True) + "\n")
            t = child.find("table")
            if t:
                walk(child, depth + 1)
        elif name == "p" or (name == "div" and "ltx_para" in cls):
            txt = child.get_text(" ", strip=True)
            if txt:
                out.append(txt + "\n")
        elif name in ("section", "div", "article", "li", "ul", "ol", "blockquote", "span", "figure"):
            walk(child, depth + 1)

walk(art)
text = "\n".join(out)
text = re.sub(r"\n{3,}", "\n\n", text)
with open(dst, "w", encoding="utf-8") as f:
    f.write(text)
print("wrote", dst, len(text), "chars")
