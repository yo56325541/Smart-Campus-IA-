import json, sys, re, httpx
from bs4 import BeautifulSoup
corpus, out = sys.argv[1], sys.argv[2]
docs = json.load(open(corpus, encoding="utf-8"))
res = {}
def items(node):
    lis = [li.get_text(" ", strip=True) for li in node.find_all("li")]
    if lis: return [x for x in lis if x]
    return [x.strip() for x in node.get_text("\n").split("\n") if x.strip()]
with httpx.Client(follow_redirects=True, timeout=40, headers={"User-Agent": "Mozilla/5.0"}) as c:
    for d in docs:
        if d["etablissement"] != "ISB": continue
        s = BeautifulSoup(c.get(d["source_url"]).text, "html.parser")
        plan = []
        # 1) tables : colonnes = semestres
        for tb in s.find_all("table"):
            rows = tb.find_all("tr")
            sems = []
            for r in rows:
                cells = r.find_all(["td", "th"])
                texts = [x.get_text(" ", strip=True) for x in cells]
                if all(re.match(r"(Semestre|Semester)\s*\d", t) for t in texts if t) and any(texts):
                    sems = texts; continue
                if sems and len(cells) == len(sems):
                    for h, cell in zip(sems, cells):
                        plan.append((h, items(cell)))
        # 2) onglets « Semestre N »
        if not plan:
            for t in s.select(".elementor-tab-content, [role=tabpanel]"):
                lab = t.get("aria-labelledby") or ""
                el = s.find(id=lab) if lab else None
                name = el.get_text(" ", strip=True) if el else ""
                if re.match(r"(Semestre|Semester)\s*\d", name):
                    plan.append((name, items(t)))
        res[d["document_id"]] = plan
        print(d["document_id"], [(h, len(i)) for h, i in plan])
json.dump(res, open(f"{out}/plans.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
