"""Nettoyage des données créées par les tests de bout en bout — SIMULATION PAR DÉFAUT.

Sans --apply, rien n'est modifié : le script affiche seulement ce qui serait supprimé.

Données ciblées (et uniquement celles-ci) :
- comptes dont l'adresse se termine par @test.tn ou @test.local (créés par les tests E2E) ;
- avec --include-demo-staff : en plus, les comptes de démonstration du personnel « …test@smartcampus.tn »
  et candidat.e2e@smartcampus.tn (créés le 24/11 pour essayer les rôles) — à n'utiliser que si vous n'en avez
  plus besoin ;
- tout ce qui leur est rattaché : candidatures (pièces, entretiens, résultats, historique), équivalences, profil,
  entretiens de compétences, messages envoyés, conversations et sessions visiteur liées, fichiers déposés ;
- les créneaux d'entretien ouverts par ces comptes de test ;
- les documents officiels de démonstration (identifiant licence-demo-*), et leurs fichiers.

Jamais touchés : tout autre compte (dont admin@smartcampus.tn et les comptes @gmail.com), le corpus officiel,
les formations du catalogue.

Usage :
    python scripts/cleanup_test_data.py                 # simulation (liste)
    python scripts/cleanup_test_data.py --apply         # suppression, dans une seule transaction
"""
from __future__ import annotations

import argparse
import os
import sys

from sqlalchemy import delete, or_, select

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal  # noqa: E402
from app.models import (Application, CompetenceAssessment, Conversation, Document, EquivalenceRequest,  # noqa: E402
                        InterviewSlot, Notification, OfficialDocument, User, VisitorSession)
from app.storage import StorageError, absolute_path  # noqa: E402

TEST_DOMAINS = ("@test.tn", "@test.local")
DEMO_STAFF = ("direction.test@smartcampus.tn", "responsable.academique.iit.test@smartcampus.tn",
              "responsable.academique.isb.test@smartcampus.tn", "responsable.entretien.test@smartcampus.tn",
              "candidat.e2e@smartcampus.tn")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="supprimer réellement (sinon simulation)")
    ap.add_argument("--include-demo-staff", action="store_true")
    args = ap.parse_args()

    with SessionLocal() as db:
        cond = or_(*[User.email.endswith(d) for d in TEST_DOMAINS])
        if args.include_demo_staff:
            cond = or_(cond, User.email.in_(DEMO_STAFF))
        users = db.scalars(select(User).where(cond).order_by(User.created_at)).all()
        ids = [u.id for u in users]
        apps = db.scalars(select(Application).where(Application.user_id.in_(ids))).all() if ids else []
        app_ids = [a.id for a in apps]
        docs = db.scalars(select(Document).where(or_(Document.user_id.in_(ids), Document.application_id.in_(app_ids)))
                          ).all() if ids else []
        convs = db.scalars(select(Conversation).where(Conversation.user_id.in_(ids))).all() if ids else []
        sessions = db.scalars(select(VisitorSession).where(VisitorSession.user_id.in_(ids))).all() if ids else []
        slots = db.scalars(select(InterviewSlot).where(or_(InterviewSlot.created_by.in_(ids),
                                                           InterviewSlot.booked_application_id.in_(app_ids)))
                           ).all() if ids else []
        # Documents officiels de démonstration créés par les tests (publiés ou non : ils ne doivent pas rester
        # dans le corpus du chatbot)
        demo_docs = db.scalars(select(OfficialDocument).where(OfficialDocument.slug.like("licence-demo-%"))).all()
        counts = {
            "comptes": len(users), "candidatures": len(apps), "pièces déposées": len(docs),
            "équivalences": len(db.scalars(select(EquivalenceRequest).where(EquivalenceRequest.user_id.in_(ids))).all()) if ids else 0,
            "entretiens de compétences": len(db.scalars(select(CompetenceAssessment).where(CompetenceAssessment.user_id.in_(ids))).all()) if ids else 0,
            "messages (notifications)": len(db.scalars(select(Notification).where(Notification.user_id.in_(ids))).all()) if ids else 0,
            "conversations": len(convs), "sessions visiteur liées": len(sessions),
            "créneaux d'entretien": len(slots), "documents officiels de démonstration": len(demo_docs),
        }
        files = [d.file_path for d in docs if d.file_path] + [d.file_path for d in demo_docs if d.file_path]

        print("SIMULATION — rien n'est modifié\n" if not args.apply else "SUPPRESSION\n")
        print("Comptes :")
        for u in users:
            print(f"  - {u.email:<52} {u.role.value:<28} créé le {u.created_at:%Y-%m-%d}")
        print("\nÉléments rattachés :")
        for k, v in counts.items():
            print(f"  {k:<40} {v}")
        print(f"  {'fichiers sur disque':<40} {len(files)}")
        for d in demo_docs:
            etat = f"supprimé le {d.deleted_at:%Y-%m-%d}" if d.deleted_at else ("PUBLIÉ, visible par le chatbot" if d.is_published else "non publié")
            print(f"    · document officiel {d.slug} ({etat})")

        if not args.apply:
            print("\nPour supprimer : python scripts/cleanup_test_data.py --apply"
                  + (" --include-demo-staff" if args.include_demo_staff else ""))
            return

        # Conversations rattachées (la clé étrangère les rendrait sinon anonymes au lieu de les supprimer)
        for conv in convs:
            db.delete(conv)
        for slot in slots:
            db.delete(slot)
        for d in demo_docs:
            db.delete(d)
        db.flush()
        for s in sessions:
            db.delete(s)
        db.execute(delete(User).where(User.id.in_(ids)))  # cascade : candidatures, pièces, profil, équivalences…
        db.commit()
        removed = 0
        for rel in files:
            try:
                path = absolute_path(rel)
                if path.exists():
                    path.unlink()
                    removed += 1
            except StorageError:
                pass
        print(f"\nTerminé : {len(users)} compte(s) et leurs données supprimés, {removed} fichier(s) effacé(s).")


if __name__ == "__main__":
    main()
