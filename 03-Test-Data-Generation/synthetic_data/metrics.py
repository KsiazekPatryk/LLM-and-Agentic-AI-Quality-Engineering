"""Quality metrics; semantic diversity is explicitly a lexical proxy."""

from collections import Counter, defaultdict
from itertools import combinations
import re

import pandas as pd
from pydantic import Field

from .models import StrictModel
from .scenarios import CATEGORY, LANGUAGES, SCENARIOS
from .validation import ACCOUNT_TOKEN, NUMBER_TOKEN, Review, normalize_prompt


class Gates(StrictModel):
    min_data_validity: float = Field(ge=0, le=1)
    min_dataset_coverage: float = Field(ge=0, le=1)
    max_duplicate_rate: float = Field(ge=0, le=1)


def diversity_proxy(cases) -> float | None:
    groups = defaultdict(list)
    for case in cases:
        masked = NUMBER_TOKEN.sub("number", ACCOUNT_TOKEN.sub("account", case.prompt))
        groups[case.language].append(set(re.findall(r"\w+", normalize_prompt(masked))))
    distances = [
        1 - len(a & b) / len(a | b)
        for group in groups.values() for a, b in combinations(group, 2) if a | b
    ]
    return round(sum(distances) / len(distances), 6) if distances else None


def summarize(reviews: list[Review], gates: Gates) -> dict:
    accepted = [r.case for r in reviews if r.accepted]
    required = {(scenario, language) for scenario in SCENARIOS for language in LANGUAGES}
    covered = {(case.scenario, case.language) for case in accepted}
    duplicate_count = sum(any(i in {"duplicate_id", "duplicate_prompt"} for i in r.issues) for r in reviews)
    total = len(reviews)
    validity = len(accepted) / total if total else 0.0
    coverage = len(covered & required) / len(required)
    duplicate_rate = duplicate_count / total if total else 0.0
    issues = Counter(i for r in reviews for i in r.issues)
    checks = {
        "data_validity": validity >= gates.min_data_validity,
        "dataset_coverage": coverage >= gates.min_dataset_coverage,
        "duplicate_rate": duplicate_rate <= gates.max_duplicate_rate,
        "nonempty_dataset": bool(accepted),
    }
    # Pandas coverage matrix includes required cells even when missing.
    matrix = pd.DataFrame(0, index=SCENARIOS, columns=LANGUAGES, dtype=int)
    for case in accepted:
        matrix.loc[case.scenario, case.language] += 1
    return {
        "reviewed_records": total, "accepted_records": len(accepted),
        "rejected_records": total - len(accepted),
        "data_validity": round(validity, 6), "dataset_coverage": round(coverage, 6),
        "covered_cells": len(covered & required), "required_cells": len(required),
        "duplicate_rate": round(duplicate_rate, 6),
        "duplicate_records": duplicate_count,
        "semantic_diversity_proxy": diversity_proxy(accepted),
        "diversity_method": "mean masked token Jaccard distance within language; not semantic equivalence",
        "category_counts": dict(Counter(CATEGORY[c.scenario] for c in accepted)),
        "language_counts": dict(Counter(c.language for c in accepted)),
        "coverage_matrix": {s: {l: int(matrix.loc[s, l]) for l in LANGUAGES} for s in SCENARIOS},
        "missing_cells": [{"scenario": s, "language": l} for s, l in sorted(required-covered)],
        "issue_counts": dict(sorted(issues.items())),
        "thresholds": gates.model_dump(), "gate_checks": checks,
        "gate_passed": all(checks.values()),
    }
