"""Deterministic, explainable course matching for equivalence pre-analysis."""

import re
import unicodedata
from decimal import Decimal
from difflib import SequenceMatcher

from .models import Course
from .schemas import CourseComparisonIn

MINIMUM_MATCH_SCORE = 70.0


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    without_marks = "".join(
        character
        for character in decomposed
        if unicodedata.category(character) != "Mn"
    )
    return re.sub(r"[^\w]+", " ", without_marks, flags=re.UNICODE).strip()


def _match_score(source_name: str, target_name: str, source_credits, target_credits) -> float:
    source_normalized = _normalize(source_name)
    target_normalized = _normalize(target_name)
    if not source_normalized or not target_normalized:
        return 0.0

    sequence_score = SequenceMatcher(
        None, source_normalized, target_normalized
    ).ratio()
    source_tokens = set(source_normalized.split())
    target_tokens = set(target_normalized.split())
    token_score = len(source_tokens & target_tokens) / max(
        len(source_tokens | target_tokens), 1
    )
    name_score = 0.7 * sequence_score + 0.3 * token_score

    if source_credits is None:
        return round(name_score * 100, 1)

    source_value = Decimal(source_credits)
    target_value = Decimal(target_credits)
    if source_value == 0 and target_value == 0:
        credit_score = 1.0
    elif source_value == 0 or target_value == 0:
        credit_score = 0.0
    else:
        credit_score = min(source_value, target_value) / max(
            source_value, target_value
        )

    return round((0.8 * name_score + 0.2 * float(credit_score)) * 100, 1)


def compare_courses(
    equivalence_id,
    program_id,
    request: CourseComparisonIn,
    target_courses: list[Course],
) -> dict:
    """Match each source course to at most one target course and total credits."""

    candidates = []
    for source_index, source in enumerate(request.source_courses):
        for target_index, target in enumerate(target_courses):
            candidates.append(
                (
                    _match_score(
                        source.name,
                        target.name,
                        source.credits_ects,
                        target.credits_ects,
                    ),
                    source_index,
                    target_index,
                )
            )

    assigned: dict[int, tuple[int, float]] = {}
    used_targets: set[int] = set()
    for score, source_index, target_index in sorted(
        candidates, key=lambda candidate: candidate[0], reverse=True
    ):
        if score < MINIMUM_MATCH_SCORE:
            break
        if source_index in assigned or target_index in used_targets:
            continue
        assigned[source_index] = (target_index, score)
        used_targets.add(target_index)

    matches = []
    recognized_credits = Decimal("0")
    for source_index, source in enumerate(request.source_courses):
        assignment = assigned.get(source_index)
        if assignment:
            target_index, score = assignment
            target = target_courses[target_index]
            recognized_credits += Decimal(target.credits_ects)
            matches.append(
                {
                    "source_name": source.name,
                    "source_credits_ects": source.credits_ects,
                    "matched": True,
                    "target_course_id": target.id,
                    "target_name": target.name,
                    "target_credits_ects": target.credits_ects,
                    "match_score": score,
                    "credits_proposed_for_recognition": target.credits_ects,
                }
            )
            continue

        best_candidate = max(
            (
                (score, target_courses[target_index])
                for score, candidate_source_index, target_index in candidates
                if candidate_source_index == source_index
            ),
            key=lambda candidate: candidate[0],
            default=None,
        )
        matches.append(
            {
                "source_name": source.name,
                "source_credits_ects": source.credits_ects,
                "matched": False,
                "target_course_id": None,
                "target_name": None,
                "target_credits_ects": None,
                "match_score": None,
                "credits_proposed_for_recognition": Decimal("0"),
                "best_candidate_course_id": (
                    best_candidate[1].id if best_candidate else None
                ),
                "best_candidate_name": (
                    best_candidate[1].name if best_candidate else None
                ),
                "best_candidate_score": (
                    best_candidate[0] if best_candidate else 0.0
                ),
            }
        )

    total_target_credits = sum(
        (Decimal(course.credits_ects) for course in target_courses),
        start=Decimal("0"),
    )
    coverage = (
        float(recognized_credits / total_target_credits * 100)
        if total_target_credits
        else 0.0
    )

    return {
        "equivalence_id": equivalence_id,
        "program_id": program_id,
        "source_courses_count": len(request.source_courses),
        "target_courses_count": len(target_courses),
        "matched_courses_count": len(assigned),
        "unmatched_courses_count": len(request.source_courses) - len(assigned),
        "total_target_credits_ects": total_target_credits,
        "credits_proposed_for_recognition": recognized_credits,
        "target_credit_coverage_pct": round(coverage, 2),
        "minimum_match_score": MINIMUM_MATCH_SCORE,
        "matches": matches,
        "human_review_required": True,
        "notice": (
            "Correspondances indicatives calculées à partir des intitulés et "
            "des crédits ECTS ; validation par un responsable académique requise."
        ),
    }
