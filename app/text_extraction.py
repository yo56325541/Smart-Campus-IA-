"""Extraction du texte des documents déposés (SA-44), sans dépendance externe.

Formats : PDF (flux compressés, polices avec table ToUnicode ou chaînes littérales), DOCX, HTML, TXT / Markdown.
Le résultat est normalisé (espaces, lignes vides) ; un échec est signalé, jamais masqué.
"""
from __future__ import annotations

import html
import io
import re
import zipfile
import zlib
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Dict, List, Optional

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".html", ".htm", ".txt", ".md"}


@dataclass
class Extraction:
    text: str
    status: str            # "ok" | "vide" | "echec" | "format_non_supporte"
    method: str
    error: Optional[str] = None


def clean_text(text: str) -> str:
    text = html.unescape(text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def extract_text(data: bytes, filename: str, mime_type: str = "") -> Extraction:
    name = (filename or "").lower()
    ext = name[name.rfind("."):] if "." in name else ""
    try:
        if ext == ".pdf" or mime_type == "application/pdf" or data[:5] == b"%PDF-":
            text, method = _pdf_text(data), "pdf"
        elif ext == ".docx" or "wordprocessingml" in mime_type:
            text, method = _docx_text(data), "docx"
        elif ext in (".html", ".htm") or "html" in mime_type:
            text, method = _html_text(_decode(data)), "html"
        elif ext in (".txt", ".md") or mime_type.startswith("text/"):
            text, method = _decode(data), "texte"
        else:
            return Extraction("", "format_non_supporte", "aucune", f"Format non supporté : {ext or mime_type}")
    except Exception as exc:  # fichier corrompu, chiffré, etc.
        return Extraction("", "echec", ext.lstrip(".") or "inconnu", str(exc)[:300])
    text = clean_text(text)
    return Extraction(text, "ok" if len(text) >= 20 else "vide", method,
                      None if len(text) >= 20 else "Aucun texte exploitable (document scanné ?)")


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------
class _HTMLText(HTMLParser):
    _SKIP = {"script", "style", "noscript", "head", "svg"}
    _BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self.skip += 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP and self.skip:
            self.skip -= 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def _html_text(source: str) -> str:
    parser = _HTMLText()
    parser.feed(source)
    return "".join(parser.parts)


# ---------------------------------------------------------------------------
# DOCX (XML dans une archive ZIP)
# ---------------------------------------------------------------------------
def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", " ", xml)
    return re.sub(r"<[^>]+>", "", xml)


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------
_OBJ = re.compile(rb"(\d+)\s+0\s+obj(.*?)endobj", re.S)


def _stream(body: bytes) -> Optional[bytes]:
    m = re.search(rb"stream\r?\n(.*?)\r?\n?endstream", body, re.S)
    if not m:
        return None
    raw = m.group(1)
    if b"FlateDecode" in body:
        try:
            return zlib.decompress(raw)
        except zlib.error:
            return zlib.decompressobj().decompress(raw)
    return raw


def _cmap(text: bytes) -> Dict[int, str]:
    cmap: Dict[int, str] = {}
    for block in re.findall(rb"beginbfchar(.*?)endbfchar", text, re.S):
        for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            cmap[int(src, 16)] = bytes.fromhex(dst.decode()).decode("utf-16-be", "replace")
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", text, re.S):
        for a, b, rest in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(\[[^\]]*\]|<[0-9A-Fa-f]+>)", block):
            lo, hi = int(a, 16), int(b, 16)
            if rest.startswith(b"["):
                for i, d in enumerate(re.findall(rb"<([0-9A-Fa-f]+)>", rest)):
                    cmap[lo + i] = bytes.fromhex(d.decode()).decode("utf-16-be", "replace")
            else:
                base = int(rest[1:-1], 16)
                for i in range(hi - lo + 1):
                    cmap[lo + i] = chr(base + i)
    return cmap


def _literal(s: bytes) -> str:
    """Chaîne littérale PDF « (…) » : échappements et codes octaux, encodage Latin-1/WinAnsi."""
    out = bytearray()
    i = 0
    while i < len(s):
        c = s[i]
        if c == 0x5C and i + 1 < len(s):  # backslash
            n = s[i + 1]
            mapping = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
            if n in mapping:
                out.append(mapping[n]); i += 2; continue
            if 0x30 <= n <= 0x37:
                m = re.match(rb"[0-7]{1,3}", s[i + 1:i + 4])
                out.append(int(m.group(0), 8) & 0xFF); i += 1 + len(m.group(0)); continue
            if n in (0x0A, 0x0D):
                i += 2; continue
            out.append(n); i += 2; continue
        out.append(c)
        i += 1
    return out.decode("cp1252", "replace")


def _pdf_text(data: bytes) -> str:
    objs = {int(m.group(1)): m.group(2) for m in _OBJ.finditer(data)}

    def ref(body: bytes, key: bytes) -> Optional[int]:
        m = re.search(rb"/" + key + rb"\s+(\d+)\s+0\s+R", body)
        return int(m.group(1)) if m else None

    def fonts_of(res_body: bytes) -> Dict[bytes, Dict[int, str]]:
        fonts: Dict[bytes, Dict[int, str]] = {}
        m = re.search(rb"/Font\s*<<(.*?)>>", res_body, re.S)
        inner = m.group(1) if m else objs.get(ref(res_body, b"Font") or -1, b"")
        for name, num in re.findall(rb"/([\w.+-]+)\s+(\d+)\s+0\s+R", inner):
            fbody = objs.get(int(num), b"")
            tu = ref(fbody, b"ToUnicode")
            fonts[name] = _cmap(_stream(objs[tu]) or b"") if tu and tu in objs else {}
        return fonts

    def decode_hex(hexstr: bytes, cmap: Dict[int, str]) -> str:
        h = hexstr.decode()
        if not cmap:
            return bytes.fromhex(h if len(h) % 2 == 0 else h + "0").decode("cp1252", "replace")
        width = 4 if any(k > 255 for k in cmap) else 2
        return "".join(cmap.get(int(h[i:i + width], 16), "") for i in range(0, len(h) - width + 1, width))

    token = re.compile(
        rb"/([\w.+-]+)\s+[\d.]+\s+Tf"                       # 1 police
        rb"|\[((?:[^\]\\]|\\.)*)\]\s*TJ"                     # 2 tableau TJ
        rb"|<([0-9A-Fa-f\s]*)>\s*Tj"                          # 3 chaîne hexadécimale
        rb"|\(((?:[^()\\]|\\.)*)\)\s*(?:Tj|'|\")"            # 4 chaîne littérale
        rb"|(-?[\d.]+)\s+(-?[\d.]+)\s+T[dD]"                 # 5,6 déplacement relatif
        rb"|(?:-?[\d.]+\s+){4}(-?[\d.]+)\s+(-?[\d.]+)\s+Tm"  # 7,8 matrice de texte
        rb"|(T\*)", re.S)                                     # 9 ligne suivante

    lines_out: List[str] = []
    pages = [n for n, b in sorted(objs.items()) if re.search(rb"/Type\s*/Page\b", b)]
    for n in pages:
        body = objs[n]
        res = ref(body, b"Resources")
        fonts = fonts_of(objs[res] if res and res in objs else body)
        contents: List[bytes] = []
        single = ref(body, b"Contents")
        if single and single in objs and _stream(objs[single]) is not None:
            contents.append(_stream(objs[single]) or b"")
        else:
            arr = re.search(rb"/Contents\s*\[(.*?)\]", body, re.S)
            for num in re.findall(rb"(\d+)\s+0\s+R", arr.group(1) if arr else b""):
                contents.append(_stream(objs.get(int(num), b"")) or b"")
        cur: Dict[int, str] = {}
        line: List[str] = []
        y: Optional[float] = None
        for cs in contents:
            for tok in token.finditer(cs):
                if tok.group(1) is not None:
                    cur = fonts.get(tok.group(1), {})
                elif tok.group(2) is not None:
                    piece = ""
                    for hx, lit, num in re.findall(rb"<([0-9A-Fa-f\s]*)>|\(((?:[^()\\]|\\.)*)\)|(-?[\d.]+)", tok.group(2)):
                        if hx:
                            piece += decode_hex(re.sub(rb"\s", b"", hx), cur)
                        elif lit:
                            piece += _literal(lit)
                        elif num and float(num) < -200:
                            piece += " "
                    line.append(piece)
                elif tok.group(3) is not None:
                    line.append(decode_hex(re.sub(rb"\s", b"", tok.group(3)), cur))
                elif tok.group(4) is not None:
                    line.append(_literal(tok.group(4)))
                elif tok.group(9):
                    lines_out.append("".join(line)); line = []
                else:
                    if tok.group(5) is not None:
                        moved = abs(float(tok.group(6))) > 1
                    else:
                        ny = float(tok.group(8))
                        moved = y is not None and abs(ny - y) > 1
                        y = ny
                    if moved and line:
                        lines_out.append("".join(line)); line = []
        if line:
            lines_out.append("".join(line))
        lines_out.append("")
    return "\n".join(lines_out)
