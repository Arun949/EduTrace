"""
CF2 — Student clustering by gap profile (K-Means / DBSCAN).

Groups students who share a root cause so the teacher sees
"14 students share this gap" in the dashboard cluster view.
"""

from __future__ import annotations
import numpy as np
from sklearn.cluster import KMeans
from app.graph.knowledge_graph import get_all_concept_ids


def build_feature_matrix(
    student_gap_profiles: dict[str, dict[str, str]],
    subject: str = "maths",
) -> tuple[list[str], np.ndarray]:
    """
    student_gap_profiles: {student_id: {concept_id: "understood"|"partial"|"gap"}}
    Returns (student_ids, feature_matrix) where each row is a student's
    encoded gap vector (0=understood, 0.5=partial, 1=gap).
    """
    concept_ids = get_all_concept_ids(subject)
    status_map = {"understood": 0.0, "partial": 0.5, "gap": 1.0}
    student_ids = list(student_gap_profiles.keys())
    matrix = np.zeros((len(student_ids), len(concept_ids)))
    for i, sid in enumerate(student_ids):
        gaps = student_gap_profiles[sid]
        for j, cid in enumerate(concept_ids):
            matrix[i, j] = status_map.get(gaps.get(cid, "understood"), 0.0)
    return student_ids, matrix


def cluster_students(
    student_gap_profiles: dict[str, dict[str, str]],
    n_clusters: int = 4,
    subject: str = "maths",
) -> dict[str, int]:
    """Returns {student_id: cluster_id}."""
    if len(student_gap_profiles) < 2:
        return {sid: 0 for sid in student_gap_profiles}

    student_ids, matrix = build_feature_matrix(student_gap_profiles, subject)
    k = min(n_clusters, len(student_ids))
    kmeans = KMeans(n_clusters=k, random_state=42, n_init="auto")
    labels = kmeans.fit_predict(matrix)
    return dict(zip(student_ids, labels.tolist()))
