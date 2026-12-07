"""Audit de sécurité : accès aux fichiers et documents, permissions par rôle, dépôts de fichiers, en-têtes."""
import zlib

from app.config import settings

from .conftest import ADMIN, H


def _admin(c):
    return c.post("/auth/login", json=ADMIN).json()["access_token"]


def _candidate(c, email):
    r = c.post("/auth/register", json={"email": email, "password": "Password123!"})
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _pdf(text: str) -> bytes:
    stream = zlib.compress(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1"))
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
            b"<< /Length " + str(len(stream)).encode() + b" /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = b"%PDF-1.4\n"
    for i, o in enumerate(objs, 1):
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    return out + b"trailer << /Root 1 0 R >>\n%%EOF"


def _application(c, adm, tok, slug):
    prog = c.post("/programs", headers=H(adm), json={"slug": slug, "institution": "IIT", "level": "licence",
                                                    "name": f"Licence {slug}", "duration_years": 3}).json()
    return c.post("/applications", json={"program_id": prog["id"], "academic_year": "2027-2028"},
                  headers=H(tok)).json()["id"]


def test_candidate_cannot_read_another_candidates_file_through_a_forged_path(c):
    adm = _admin(c)
    victim, attacker = _candidate(c, "victime.secu@test.tn"), _candidate(c, "attaquant.secu@test.tn")
    app_v = _application(c, adm, victim, "licence-secu-victime")
    app_a = _application(c, adm, attacker, "licence-secu-attaquant")
    secret = _pdf("Releve de notes confidentiel de la victime")
    stored = c.post(f"/applications/{app_v}/documents/upload", headers=H(victim), data={"document_type": "cin"},
                    files={"file": ("cin.pdf", secret, "application/pdf")}).json()
    # L'attaquant déclare, par l'ancienne API JSON, une pièce pointant vers le fichier de la victime
    forged = c.post(f"/applications/{app_a}/documents", headers=H(attacker),
                    json={"filename": "vol.pdf", "file_path": stored["file_path"]}).json()
    r = c.get(f"/documents/{forged['id']}/file", headers=H(attacker))
    assert r.status_code == 404 and secret not in r.content
    # Même chose via une nouvelle version déclarée en JSON
    c.post(f"/documents/{forged['id']}/versions", headers=H(attacker), json={"file_path": stored["file_path"]})
    assert c.get(f"/documents/{forged['id']}/file", headers=H(attacker)).status_code == 404
    # Le propriétaire et le personnel y accèdent toujours
    assert c.get(f"/documents/{stored['id']}/file", headers=H(victim)).content == secret
    assert c.get(f"/documents/{stored['id']}/file", headers=H(adm)).content == secret
    assert c.get(f"/documents/{stored['id']}/file", headers=H(attacker)).status_code == 404


def test_uploads_are_limited_and_content_checked(c, monkeypatch):
    adm = _admin(c)
    tok = _candidate(c, "depot.secu@test.tn")
    app_id = _application(c, adm, tok, "licence-secu-depot")
    monkeypatch.setattr(settings, "upload_max_bytes", 2048)
    big = c.post(f"/applications/{app_id}/documents/upload", headers=H(tok),
                 files={"file": ("gros.pdf", b"%PDF-1.4\n" + b"0" * 5000, "application/pdf")})
    assert big.status_code == 413
    fake_png = c.post(f"/applications/{app_id}/documents/upload", headers=H(tok),
                      files={"file": ("photo.png", b"<script>alert(1)</script>", "image/png")})
    assert fake_png.status_code == 422
    fake_docx = c.post(f"/applications/{app_id}/documents/upload", headers=H(tok),
                       files={"file": ("cv.docx", b"pas une archive", "application/octet-stream")})
    assert fake_docx.status_code == 422
    traversal = c.post(f"/applications/{app_id}/documents/upload", headers=H(tok),
                       files={"file": ("../../../etc/passwd.pdf", _pdf("ok"), "application/pdf")})
    assert traversal.status_code == 201 and ".." not in traversal.json()["file_path"]


def test_served_files_cannot_run_in_the_browser(c):
    adm = _admin(c)
    page = b"<html><body><script>fetch('/x')</script>Fiche de formation officielle en informatique.</body></html>"
    r = c.post("/official-documents/upload", headers=H(adm), data={"slug": "doc-secu-html-iit", "title": "Doc HTML"},
               files={"file": ("fiche.html", page, "text/html")})
    assert r.status_code == 201, r.text
    f = c.get("/official-documents/doc-secu-html-iit/file", headers=H(adm))
    assert f.status_code == 200
    assert f.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in f.headers["content-security-policy"]
    assert f.headers["content-disposition"].startswith("attachment")
    c.delete("/official-documents/doc-secu-html-iit", headers=H(adm))


def test_role_permissions_on_new_endpoints(c):
    adm = _admin(c)
    tok = _candidate(c, "roles.secu@test.tn")
    sess = c.post("/sessions").json()["session_token"]
    body = {"slug": "doc-secu-roles-iit", "title": "Doc rôles", "content": "Contenu de test suffisamment long ici."}
    assert c.post("/official-documents", json=body, headers=H(session=sess)).status_code == 401
    assert c.post("/official-documents", json=body, headers=H(tok)).status_code == 403
    for path in ("/admin/vector-sync/status", "/official-documents/licence-seier-iit/chunks",
                 "/official-documents/licence-seier-iit/file"):
        assert c.get(path, headers=H(tok)).status_code == 403, path
    assert c.post("/admin/vector-sync/run", headers=H(tok)).status_code == 403
    assert c.post("/interview-slots", json={"slots": [{"starts_at": "2030-01-01T10:00:00Z"}]},
                  headers=H(tok)).status_code == 403
    assert c.get("/interview-slots").status_code == 401
    assert c.get("/users/me/competence-report", headers=H(session=sess)).status_code == 401
    assert c.post("/users/me/competence-assessment/start", headers=H(adm)).status_code == 403
    # Document non publié : invisible du public, visible du personnel
    c.post("/official-documents", json={**body, "is_published": False}, headers=H(adm))
    assert c.get("/official-documents/doc-secu-roles-iit").status_code == 404
    assert c.get("/official-documents/doc-secu-roles-iit", headers=H(tok)).status_code == 404
    assert c.get("/official-documents/doc-secu-roles-iit", headers=H(adm)).status_code == 200
    listed = c.get("/official-documents", params={"include_unpublished": True}, headers=H(tok)).json()
    assert all(d["slug"] != "doc-secu-roles-iit" for d in listed)
    c.delete("/official-documents/doc-secu-roles-iit", headers=H(adm))


def test_security_headers_on_every_response(c):
    r = c.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"
