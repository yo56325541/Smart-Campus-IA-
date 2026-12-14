import json, re, sys, glob, os
P = sys.argv[1]
out = {}
for f in sorted(glob.glob(P + "/*-isb.txt")):
    doc = os.path.basename(f)[:-4]
    L = open(f, encoding="utf-8").read().split("\n")
    tabs = {}
    tf = f[:-4] + ".tabs.txt"
    if os.path.exists(tf):
        for line in open(tf, encoding="utf-8").read().split("\n"):
            m = re.match(r"\[([^\]]*)\] (.*)", line)
            if m: tabs[m.group(1)] = m.group(2).split(" | ")
    F = {}
    for i, l in enumerate(L):
        m = re.match(r"(Prérequis|Durée|Date début)\s*:\s*(.+)", l)
        if m: F[m.group(1)] = m.group(2)
        if l in ("Langue", "Crédit", "Date limite d'inscription") and i + 1 < len(L):
            F[l] = L[i + 1]
    persp = []
    for k, v in tabs.items():
        if k.startswith("Perspective"):
            persp = v
    if not persp and "PERSPECTIVES" in L:
        i = L.index("PERSPECTIVES") + 1
        while i < len(L) and L[i] != "Admission":
            persp.append(L[i]); i += 1
    F["perspectives"] = persp
    for k in ("Description", "Plan d'étude", "Plan d'étude (AI-oriented)", "Conditions de validation", "Étudier à l'étranger"):
        if k in tabs: F["tab:" + k] = tabs[k]
    out[doc] = F
json.dump(out, open(P + "/fields.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for d, F in out.items():
    print("##", d, {k: v for k, v in F.items() if not isinstance(v, list)})
    print("   PERSP:", " ; ".join(F["perspectives"])[:900])
