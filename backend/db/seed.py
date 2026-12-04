"""Idempotent SQLite seed script for Vyom AI demo workspaces (student: Alex).

Run from the repository root:
    python -m backend.db.seed
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Literal, Optional, Union

from .crud import (
    add_concept_edge,
    create_material,
    create_workspace,
    delete_workspace,
    record_attempt,
    upsert_concept,
)
from .database import init_db

STEM_WORKSPACE_ID = "ws-alex-stem"
IELTS_WORKSPACE_ID = "ws-alex-ielts"


def _seed_stem_workspace(db_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Seed Alex's ML Backpropagation & Gradient Descent workspace."""
    delete_workspace(STEM_WORKSPACE_ID, db_path=db_path)
    create_workspace(
        name="Alex — ML Backpropagation & Gradient Descent",
        mode="stem",
        workspace_id=STEM_WORKSPACE_ID,
        db_path=db_path,
    )

    materials = [
        (
            "mat-stem-pdf",
            "deep_learning_ch4_backprop.pdf",
            "pdf",
            (
                "Page 12: Backpropagation applies the multivariate Chain Rule recursively "
                "from output loss L back through hidden layers: dL/dW = (dL/da) * (da/dz) * (dz/dW). "
                "Page 44: Learning Rate Scheduling (cosine decay or step decay) reduces eta over "
                "epochs to prevent oscillation near local minima."
            ),
            "/previews/deep_learning_ch4_backprop.png",
        ),
        (
            "mat-stem-pptx",
            "lecture05_gradient_descent.pptx",
            "pptx",
            (
                "Slide 12: Weight updates move in the NEGATIVE gradient direction: "
                "theta_new = theta_old - eta * grad(L). Adding +eta*grad(L) performs gradient ascent."
            ),
            "/previews/lecture05_gradient_descent.png",
        ),
        (
            "mat-stem-typed",
            "alex_typed_summary.txt",
            "typed",
            "Gradient Descent minimizes MSE and Cross-Entropy loss functions by taking iterative steps.",
            None,
        ),
        (
            "mat-stem-hw",
            "alex_handwritten_backprop_notes.jpg",
            "handwritten",
            (
                "Backprop notes (Alex): Update rule w = w + lr * dL/dw [CONTRADICTION: wrong sign]. "
                "Chain rule multiplies local gradients. (Missing section on Learning Rate Scheduling)."
            ),
            "/previews/alex_handwritten_backprop_notes.jpg",
        ),
    ]
    for mid, fname, stype, ocr, preview in materials:
        create_material(
            workspace_id=STEM_WORKSPACE_ID,
            filename=fname,
            source_type=stype,  # type: ignore[arg-type]
            ocr_text=ocr,
            preview_path=preview,
            material_id=mid,
            db_path=db_path,
        )

    # 10-node Concept DAG matching frontend/mocks/graph.json
    concepts = [
        ("c-derivatives", "Derivatives", 0.92, "MASTERED"),
        ("c-chain-rule", "Chain Rule", 0.34, "GAP"),
        ("c-partial-derivatives", "Partial Derivatives", 0.58, "DEVELOPING"),
        ("c-gradient-vector", "Gradient Vector", 0.85, "MASTERED"),
        ("c-loss-function", "Loss Functions (MSE & Cross-Entropy)", 0.88, "MASTERED"),
        ("c-gradient-descent", "Gradient Descent", 0.62, "DEVELOPING"),
        ("c-lr-scheduling", "Learning Rate Scheduling", 0.25, "GAP"),
        ("c-backpropagation", "Backpropagation", 0.28, "GAP"),
        ("c-vanishing-gradients", "Vanishing Gradients", 0.51, "DEVELOPING"),
        ("c-weight-init", "Weight Initialization (Xavier/He)", 0.79, "MASTERED"),
    ]
    for cid, label, score, status in concepts:
        upsert_concept(
            workspace_id=STEM_WORKSPACE_ID,
            label=label,
            mastery_score=score,
            status=status,  # type: ignore[arg-type]
            concept_id=cid,
            db_path=db_path,
        )

    edges = [
        ("c-derivatives", "c-chain-rule"),
        ("c-derivatives", "c-partial-derivatives"),
        ("c-chain-rule", "c-partial-derivatives"),
        ("c-partial-derivatives", "c-gradient-vector"),
        ("c-partial-derivatives", "c-backpropagation"),
        ("c-chain-rule", "c-backpropagation"),
        ("c-loss-function", "c-gradient-descent"),
        ("c-gradient-vector", "c-gradient-descent"),
        ("c-gradient-descent", "c-lr-scheduling"),
        ("c-backpropagation", "c-vanishing-gradients"),
        ("c-weight-init", "c-vanishing-gradients"),
    ]
    for src, tgt in edges:
        add_concept_edge(STEM_WORKSPACE_ID, src, tgt, db_path=db_path)

    # Seed realistic past attempts for Alex
    record_attempt(
        workspace_id=STEM_WORKSPACE_ID,
        concept_id="c-derivatives",
        question_id="q-seed-deriv-1",
        difficulty="easy",
        question_type="mcq",
        is_correct=True,
        answer="2*x*cos(x^2)",
        mistake_type=None,
        attempt_id="att-stem-1",
        db_path=db_path,
    )
    record_attempt(
        workspace_id=STEM_WORKSPACE_ID,
        concept_id="c-gradient-descent",
        question_id="q-seed-gd-1",
        difficulty="medium",
        question_type="mcq",
        is_correct=False,
        answer="theta = theta + eta * grad(L)",
        mistake_type="conceptual_misconception",
        attempt_id="att-stem-2",
        db_path=db_path,
    )
    record_attempt(
        workspace_id=STEM_WORKSPACE_ID,
        concept_id="c-backpropagation",
        question_id="q-seed-bp-1",
        difficulty="hard",
        question_type="feynman",
        is_correct=False,
        answer="Backprop just averages the weights backwards without multiplying derivatives.",
        mistake_type="missing_prerequisite",
        attempt_id="att-stem-3",
        db_path=db_path,
    )

    return {
        "workspace_id": STEM_WORKSPACE_ID,
        "name": "Alex — ML Backpropagation & Gradient Descent",
        "mode": "stem",
        "student": "Alex",
        "concepts_count": len(concepts),
        "materials_count": len(materials),
    }


def _seed_ielts_workspace(db_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Seed Alex's IDP | IELTS Academic Writing Task 2 workspace."""
    delete_workspace(IELTS_WORKSPACE_ID, db_path=db_path)
    create_workspace(
        name="Alex — IELTS Academic Writing Task 2",
        mode="ielts",
        workspace_id=IELTS_WORKSPACE_ID,
        db_path=db_path,
    )

    materials = [
        (
            "mat-ielts-pdf",
            "idp_ielts_band_descriptors.pdf",
            "pdf",
            (
                "Band 7+ Coherence & Cohesion: Logically organizes information and ideas; uses a "
                "range of cohesive devices appropriately without mechanical overuse. "
                "Grammatical Range & Accuracy: Uses a variety of complex structures with frequent error-free sentences."
            ),
            "/previews/idp_ielts_band_descriptors.png",
        ),
        (
            "mat-ielts-pptx",
            "ielts_task2_essay_blueprint.pptx",
            "pptx",
            "Slide 6: Every body paragraph requires a clear topic sentence linked back to the thesis.",
            "/previews/ielts_task2_essay_blueprint.png",
        ),
        (
            "mat-ielts-hw",
            "alex_handwritten_essay_draft.jpg",
            "handwritten",
            (
                "In my opinion technology is good. Moreover, it helps students. Moreover, "
                "schools use laptops. [Note Auditor: repetitive 'Moreover' linking + missing concession paragraph]."
            ),
            "/previews/alex_handwritten_essay_draft.jpg",
        ),
    ]
    for mid, fname, stype, ocr, preview in materials:
        create_material(
            workspace_id=IELTS_WORKSPACE_ID,
            filename=fname,
            source_type=stype,  # type: ignore[arg-type]
            ocr_text=ocr,
            preview_path=preview,
            material_id=mid,
            db_path=db_path,
        )

    concepts = [
        ("ielts-thesis-clarity", "Thesis & Position Clarity", 0.86, "MASTERED"),
        ("ielts-task-response", "Task Response", 0.64, "DEVELOPING"),
        ("ielts-topic-sentences", "Paragraph Topic Sentences", 0.35, "GAP"),
        ("ielts-cohesive-devices", "Cohesive Devices & Referencing", 0.38, "GAP"),
        ("ielts-coherence-cohesion", "Coherence & Cohesion", 0.32, "GAP"),
        ("ielts-academic-collocations", "Academic Collocations", 0.56, "DEVELOPING"),
        ("ielts-lexical-resource", "Lexical Resource", 0.59, "DEVELOPING"),
        ("ielts-complex-clauses", "Complex Clause Linking", 0.81, "MASTERED"),
        ("ielts-grammatical-range", "Grammatical Range & Accuracy", 0.76, "MASTERED"),
    ]
    for cid, label, score, status in concepts:
        upsert_concept(
            workspace_id=IELTS_WORKSPACE_ID,
            label=label,
            mastery_score=score,
            status=status,  # type: ignore[arg-type]
            concept_id=cid,
            db_path=db_path,
        )

    edges = [
        ("ielts-thesis-clarity", "ielts-task-response"),
        ("ielts-topic-sentences", "ielts-coherence-cohesion"),
        ("ielts-cohesive-devices", "ielts-coherence-cohesion"),
        ("ielts-academic-collocations", "ielts-lexical-resource"),
        ("ielts-complex-clauses", "ielts-grammatical-range"),
        ("ielts-coherence-cohesion", "ielts-task-response"),
    ]
    for src, tgt in edges:
        add_concept_edge(IELTS_WORKSPACE_ID, src, tgt, db_path=db_path)

    record_attempt(
        workspace_id=IELTS_WORKSPACE_ID,
        concept_id="ielts-coherence-cohesion",
        question_id="q-ielts-seed-1",
        difficulty="medium",
        question_type="feynman",
        is_correct=False,
        answer="I just put Moreover at the start of every sentence to connect ideas.",
        mistake_type="missing_prerequisite",
        attempt_id="att-ielts-1",
        db_path=db_path,
    )

    return {
        "workspace_id": IELTS_WORKSPACE_ID,
        "name": "Alex — IELTS Academic Writing Task 2",
        "mode": "ielts",
        "student": "Alex",
        "concepts_count": len(concepts),
        "materials_count": len(materials),
    }


def seed_all(db_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Initialize SQLite and seed both STEM and IELTS sample workspaces."""
    resolved = init_db(db_path)
    stem_info = _seed_stem_workspace(resolved)
    ielts_info = _seed_ielts_workspace(resolved)
    return {"db_path": str(resolved), "stem": stem_info, "ielts": ielts_info}


def seed_sample_workspace(
    mode: Literal["stem", "ielts"] = "stem",
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Seed sample workspaces and return the active workspace metadata for the requested mode."""
    summary = seed_all(db_path=db_path)
    active = summary["ielts"] if mode == "ielts" else summary["stem"]
    return {
        **active,
        "available_workspaces": {
            "stem": STEM_WORKSPACE_ID,
            "ielts": IELTS_WORKSPACE_ID,
        },
    }


if __name__ == "__main__":
    result = seed_all()
    print(f"[Vyom AI] Seeded database at: {result['db_path']}")
    print(f"  - STEM workspace:  {result['stem']['workspace_id']} ({result['stem']['concepts_count']} concepts)")
    print(f"  - IELTS workspace: {result['ielts']['workspace_id']} ({result['ielts']['concepts_count']} concepts)")
