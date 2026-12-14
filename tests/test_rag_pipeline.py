"""Pipeline RAG dense (app/rag_pipeline.py) : compréhension, validation, query builder, recherche vectorielle dense
(filtre de métadonnées quand la formation est identifiée), orchestration LangGraph et intégration à la génération."""
import pytest

from app import llm_nlu as nlu
from app import rag_pipeline as rp
from app.config import settings
from app.services_llm import llm_connector, nlu_index

ENG_ADMISSION = set(nlu.ENGINEERING_ADMISSION_DOCS)


def run(q, history=None, semantic=None, **kw):
    return rp.run_pipeline(q, history or [], index=nlu_index(), semantic_search=semantic, **kw)


def ids(result):
    return [d["document_id"] for d in result.docs]


@pytest.fixture
def llm_mode():
    old = settings.nlu_llm_mode
    yield lambda mode: setattr(settings, "nlu_llm_mode", mode)
    settings.nlu_llm_mode = old


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def test_langgraph_graph_has_the_expected_steps_and_routes():
    graph = rp.build_graph().get_graph()
    assert {"rules_nlu", "llm_nlu", "validate", "clarify", "catalogue", "retrieve", "rerank"} <= set(graph.nodes)
    r = run("ena kamalt prepa w n7eb na3mil cycle ingenieur")
    assert [t.split("(")[0] for t in r.trace] == ["rules_nlu", "validate", "retrieve", "rerank"]
    assert r.route == "retrieve" and r.llm_calls == 0


def test_sequential_runner_matches_langgraph():
    for q in ("ena kamalt prepa w n7eb na3mil cycle ingenieur", "C'est combien ?", "chnowa ISB ?",
              "frais d'inscription à l'IIT"):
        state = {"query": q, "history": [], "index": nlu_index(), "limit": 3,
                 "semantic_search": rp.memory_semantic_search(nlu_index()), "trace": []}
        seq = rp._run_sequential(dict(state))
        assert [d["document_id"] for d in seq.get("docs") or []] == ids(run(q)), q
        assert seq["route"] == run(q).route


def test_vague_question_is_clarified_and_catalogue_question_gets_the_catalogue():
    assert run("C'est combien ?").clarify
    r = run("chnowa ISB ?")
    assert r.route == "catalogue" and ids(r)[0].startswith("catalogue-formations")


# ---------------------------------------------------------------------------
# Entités : parcours terminé / actuel / antérieur, formation visée
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("q, first", [
    ("ena kamalt prepa w n7eb na3mil cycle ingenieur", ENG_ADMISSION),
    ("après la prépa, comment accéder au cycle ingénieur à l'IIT ?", ENG_ADMISSION),
    ("je suis en 2ème année prépa, quelles filières d'ingénieur puis-je choisir ?", ENG_ADMISSION),
    ("5lest licence informatique, nnajem nod5el cycle ingenieur informatique ?", {"ingenierie-genie-informatique-iit"}),
    ("école d'ingénieur en informatique", {"ingenierie-genie-informatique-iit"}),
])
def test_background_programme_is_context_and_the_target_is_answered(q, first):
    r = run(q)
    assert ids(r)[0] in first
    assert "cycle-preparatoire-iit" not in ids(r)[:1]
    assert "licence-informatique-presentation-generale-iit" not in ids(r)[:1]


def test_background_without_target_is_never_the_answer():
    r = run("ena 9a3ed n9ra fi prepa, chnowa el options mte3i ba3d ?")
    assert "cycle-preparatoire-iit" not in ids(r)
    assert r.analysis.completed == ["cycle-preparatoire-iit"]


def test_follow_up_questions_after_a_programme_are_not_background():
    """« chnowa el khidma ba3d licence cyber » : « ba3d » sans formation visée n'est pas un parcours antérieur."""
    assert ids(run("chnowa el khidma ba3d licence cyber ?"))[0] == "licence-reseaux-cybersecurite-iit"


# ---------------------------------------------------------------------------
# Recherche vectorielle dense (aucune recherche lexicale, aucune fusion de scores)
# ---------------------------------------------------------------------------
def test_retrieval_is_dense_only():
    from app import embeddings
    for name in ("BM25", "bm25_for", "rrf", "RRF_WEIGHTS", "rerank"):
        assert not hasattr(rp, name), name
    assert not hasattr(embeddings, "HybridEmbedder") and not hasattr(settings, "hybrid_local_weight")
    r = run("je souhaite travailler dans une banque après mes études")
    assert any(t.startswith("retrieve(dense") for t in r.trace)


class Recorder:
    """Recherche vectorielle simulée : enregistre les filtres reçus et renvoie des extraits classés."""

    def __init__(self, scores):
        self.scores, self.calls = scores, []

    def __call__(self, text, k=8, slugs=None, institution=None):
        self.calls.append({"text": text, "slugs": slugs, "institution": institution})
        hits = [(d, s) for d, s in self.scores if slugs is None or d in slugs]
        return [rp.Passage(d, 0, f"extrait {d}", s) for d, s in hits][:k]


def test_weak_alias_lets_vector_search_decide():
    """« industrie chimique et procédés » : « industriel » est un indice faible, la similarité cosinus tranche."""
    sem = Recorder([("ingenierie-genie-procedes-iit", 0.56), ("ingenierie-genie-industriel-iit", 0.5)])
    r = run("industrie chimique et procédés", semantic=sem)
    assert ids(r)[0] == "ingenierie-genie-procedes-iit" and sem.calls[0]["slugs"] is None


def test_named_programme_filters_the_vector_search_to_its_documents():
    """Formation identifiée : la recherche vectorielle ne compare que sa fiche, le document général de l'intention et
    les fiches rattachées ; la fiche et le document général sont transmis, le reste suit la similarité."""
    sem = Recorder([("licence-informatique-presentation-generale-iit", 0.4), ("frais-et-conditions-generales-iit", 0.62),
                    ("licence-mecatronique-iit", 0.55), ("licence-big-data-iit", 0.7)])
    r = run("Quels sont les frais de la licence mécatronique ?", semantic=sem)
    assert set(sem.calls[0]["slugs"]) == {"licence-mecatronique-iit", "frais-et-conditions-generales-iit"}
    assert ids(r) == ["licence-mecatronique-iit", "frais-et-conditions-generales-iit"]
    assert r.docs[0]["content"] == "extrait licence-mecatronique-iit"  # passage retrouvé, pas la fiche entière


def test_unidentified_question_searches_the_whole_corpus_by_similarity():
    sem = Recorder([("licence-finance-isb", 0.61), ("mastere-finance-entreprise-isb", 0.58),
                    ("licence-business-economics-isb", 0.52), ("licence-management-isb", 0.4)])
    r = run("je souhaite travailler dans une banque après mes études", semantic=sem)
    assert sem.calls[0]["slugs"] is None
    assert ids(r) == ["licence-finance-isb", "mastere-finance-entreprise-isb", "licence-business-economics-isb"]


def test_context_stays_within_the_character_budget():
    long = "x" * (settings.rag_context_chars - 100)
    sem = lambda text, k=8, slugs=None, institution=None: [  # noqa: E731
        rp.Passage("licence-finance-isb", 0, long, 0.7), rp.Passage("licence-management-isb", 0, long, 0.6),
        rp.Passage("licence-marketing-isb", 0, "court", 0.5)]
    r = run("je souhaite travailler dans une banque après mes études", semantic=sem)
    assert ids(r) == ["licence-finance-isb", "licence-marketing-isb"]


def test_vector_search_failure_does_not_break_the_pipeline():
    def broken(text, k=8, slugs=None, institution=None):
        raise RuntimeError("Ollama indisponible")
    r = run("je souhaite travailler dans une banque après mes études", semantic=broken)
    assert r.route == "retrieve" and r.docs == []


def test_typo_correction_does_not_turn_markets_into_procedures():
    a = nlu.analyze("gestion de portefeuille et marchés financiers", nlu_index(), [])
    assert "procedure" not in a.intents


# ---------------------------------------------------------------------------
# NLU par LLM : appelé seulement si les règles sont incertaines, sortie validée
# ---------------------------------------------------------------------------
def test_llm_is_not_called_when_rules_are_confident(monkeypatch, llm_mode):
    llm_mode("auto")
    calls = []
    monkeypatch.setattr(rp, "llm_entities", lambda text: calls.append(text) or None)
    for q in ("Quels sont les frais de la licence mécatronique ?", "ena kamalt prepa w n7eb na3mil cycle ingenieur",
              "C'est combien ?", "je veux construire des robots"):
        run(q)
    assert calls == []


def test_llm_completes_a_background_without_target(monkeypatch, llm_mode):
    llm_mode("auto")
    monkeypatch.setattr(rp, "llm_entities", lambda text: {
        "intents": ["admission"], "completed": "licence finance", "current": None,
        "wanted": "master finance", "institution": "ISB"})
    r = run("j'ai fini ma licence en finance, quelle suite possible chez vous ?")
    assert r.llm_calls == 1
    assert ids(r)[0] == "master-science-finance-isb" and "licence-finance-isb" not in ids(r)


def test_inconsistent_llm_output_is_rejected(monkeypatch, llm_mode):
    """Suite inventée dans l'autre établissement, liste d'intentions recopiée : ignorées, les règles restent."""
    llm_mode("auto")
    monkeypatch.setattr(rp, "llm_entities", lambda text: {
        "intents": ["frais", "admission", "procedure", "duree", "modules"], "completed": "licence comptabilite",
        "wanted": "cycle ingénieur", "institution": "IIT"})
    r = run("كملت ليسانس محاسبة، شنوة نجم نكمل ؟")
    assert r.llm_calls == 1
    assert not set(ids(r)) & ENG_ADMISSION and "licence-comptabilite-isb" not in ids(r)
    assert r.analysis.intents == [] or len(r.analysis.intents) <= 3


def test_llm_errors_fall_back_to_rules(monkeypatch, llm_mode):
    llm_mode("always")
    monkeypatch.setattr(rp, "llm_entities", lambda text: None)
    r = run("Quels sont les frais de la licence mécatronique ?")
    assert r.llm_calls == 1 and ids(r)[0] == "licence-mecatronique-iit"


def test_llm_entities_parses_ollama_json(monkeypatch):
    import httpx

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": '{"intents": ["admission"], "wanted": "cycle ingénieur"}'}}
    sent = {}
    monkeypatch.setattr(httpx.Client, "post", lambda self, url, json: sent.update(json) or Resp())
    assert rp.llm_entities("ena fi prepa")["wanted"] == "cycle ingénieur"
    assert sent["format"] == "json" and sent["options"]["temperature"] == 0


# ---------------------------------------------------------------------------
# Intégration à la génération
# ---------------------------------------------------------------------------
def test_reply_plan_uses_the_pipeline_documents(monkeypatch):
    plan = llm_connector._plan(None, "ena kamalt prepa w n7eb na3mil cycle ingenieur", [])
    assert plan.docs[0]["document_id"] in ENG_ADMISSION
    assert "déjà terminé" in plan.messages[-1]["content"]


def test_pipeline_errors_fall_back_to_the_vector_search_only(monkeypatch):
    """Pipeline en panne : recherche vectorielle directe (pgvector), jamais de sélection lexicale."""
    from app import services_llm

    def boom(*a, **k):
        raise RuntimeError("panne")
    monkeypatch.setattr(rp, "run_pipeline", boom)
    calls = []
    monkeypatch.setattr(services_llm, "semantic_documents",
                        lambda db, q, idx, k=3: calls.append(q) or [idx.docs["cycle-preparatoire-iit"]])
    plan = llm_connector._plan(object(), "chnowa el frais mta3 prepa", [])
    assert calls and plan.docs[0]["document_id"] == "cycle-preparatoire-iit"
    assert llm_connector._plan(None, "chnowa el frais mta3 prepa", []).docs == []


def test_weak_anchor_does_not_erase_the_programme_used_by_the_fact_checks(monkeypatch):
    """La recherche vectorielle peut ignorer une formation « faible », mais l'analyse partagée doit la garder : le
    contrôle des montants après génération en dépend (montant inventé laissé passer sinon)."""
    from app import rag_pipeline as rp
    from app.config import settings
    from app.services_llm import nlu_index
    monkeypatch.setattr(settings, "nlu_engine", "rules")
    monkeypatch.setattr(rp, "weak_anchor", lambda idx, a, d: True)
    r = rp.run_pipeline("Quels sont les frais de la licence management ?", [], index=nlu_index())
    assert "licence-management-isb" in r.analysis.anchors
