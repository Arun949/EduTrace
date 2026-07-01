"""
CF2 — GNN prerequisite reasoning (Phase 2).

Phase 1: returns None — the caller falls back to graph traversal in diagnosis.py.
Phase 2: PyTorch Geometric GNN that learns which prerequisite patterns explain
         downstream failures beyond simple ancestor tracing.

To activate Phase 2:
  pip install torch torch-geometric
  Uncomment the implementation below and train with scripts/train_gnn.py
"""

from __future__ import annotations
import numpy as np


def predict_root_cause(
    gap_vector: dict[str, str],
    concept_node_id: str,
    subject: str = "maths",
) -> str | None:
    """
    Phase 1: always returns None (triggers graph-traversal fallback).

    gap_vector: {concept_id: "understood"|"partial"|"gap"} for this student.
    concept_node_id: the concept where the failure was observed.
    Returns: root-cause concept_id or None.
    """
    # --- Phase 2: GNN inference ---
    # from app.ml._gnn_model import load_gnn_model, build_student_features
    # from app.graph.knowledge_graph import get_graph_for_subject
    # import torch
    #
    # g = get_graph_for_subject(subject)
    # model = load_gnn_model(subject)
    # if model is None:
    #     return None
    # features = build_student_features(g, gap_vector)
    # with torch.no_grad():
    #     logits = model(features)
    # predicted_idx = logits.argmax().item()
    # node_list = list(g.nodes())
    # return node_list[predicted_idx] if logits.max().item() > 0.6 else None

    return None


def build_gap_vector(gap_profiles: list) -> dict[str, str]:
    """Convert a list of GapProfile ORM objects to a concept->status dict."""
    return {gp.concept_node_id: gp.status for gp in gap_profiles}
