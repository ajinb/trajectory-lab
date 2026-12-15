"""Fill {{table_key}} placeholders in paper/src/*.md with tables from paper/tables_p2345.md and write to the site."""
import re, sys, pathlib
P = pathlib.Path(__file__).resolve().parent
tabs, cur = {}, None
for line in (P / "tables_p2345.md").read_text().splitlines():
    if line.startswith("### "): cur = line[4:].strip(); tabs[cur] = []
    elif cur and line.strip(): tabs[cur].append(line)
dest = pathlib.Path(sys.argv[1])
for src in sorted((P / "src").glob("*.md")):
    txt = src.read_text()
    missing = set(re.findall(r"\{\{(\w+)\}\}", txt)) - set(tabs)
    if missing: sys.exit(f"{src.name}: unknown tables {missing}")
    txt = re.sub(r"\{\{(\w+)\}\}", lambda m: "\n".join(tabs[m.group(1)]), txt)
    (dest / src.name).write_text(txt)
    print("wrote", dest / src.name, len(txt.split()), "words")
