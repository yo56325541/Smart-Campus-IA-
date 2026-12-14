import json, sys, re, httpx
from bs4 import BeautifulSoup
corpus, out = sys.argv[1], sys.argv[2]
docs = json.load(open(corpus, encoding="utf-8"))
seen = {}
with httpx.Client(follow_redirects=True, timeout=40, headers={"User-Agent": "Mozilla/5.0 (corpus-check)"}) as c:
    for d in docs:
        url = d["source_url"]
        if url.endswith(".pdf"):
            continue
        if url not in seen:
            r = c.get(url)
            seen[url] = (r.status_code, r.text)
        code, html = seen[url]
        soup = BeautifulSoup(html, "html.parser")
        for t in soup(["script", "style", "noscript", "header", "footer", "nav", "svg", "form"]):
            t.decompose()
        for t in soup.select("[data-elementor-type=header],[data-elementor-type=footer],.elementor-location-header,.elementor-location-footer,#site-header,#footer"):
            t.decompose()
        body = soup.find("main") or soup.body or soup
        lines = [re.sub(r"\s+", " ", l).strip() for l in body.get_text("\n").split("\n")]
        lines = [l for l in lines if l]
        dedup = []
        for l in lines:
            if not dedup or dedup[-1] != l:
                dedup.append(l)
        title = soup.title.get_text(strip=True) if soup.title else ""
        open(f"{out}/{d['document_id']}.txt", "w", encoding="utf-8").write(f"URL: {url}\nHTTP: {code}\nTITLE: {title}\n\n" + "\n".join(dedup))
        print(d["document_id"], code, len("\n".join(dedup)))
