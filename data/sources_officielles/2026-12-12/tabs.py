import json, sys, httpx
from bs4 import BeautifulSoup
corpus, out = sys.argv[1], sys.argv[2]
docs = json.load(open(corpus, encoding="utf-8"))
with httpx.Client(follow_redirects=True, timeout=40, headers={"User-Agent": "Mozilla/5.0"}) as c:
    for d in docs:
        if d["etablissement"] != "ISB":
            continue
        s = BeautifulSoup(c.get(d["source_url"]).text, "html.parser")
        lines = []
        for t in s.select(".elementor-tab-content, [role=tabpanel]"):
            lab = t.get("aria-labelledby") or t.get("id") or ""
            el = s.find(id=lab) if lab else None
            name = el.get_text(" ", strip=True) if el else lab
            items = [x.strip() for x in t.get_text("\n").split("\n") if x.strip()]
            if items:
                lines.append(f"[{name}] " + " | ".join(items))
        open(f"{out}/{d['document_id']}.tabs.txt", "w", encoding="utf-8").write("\n".join(lines))
        print(d["document_id"], len(lines))
