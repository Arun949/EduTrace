import json
import os
from pathlib import Path
import networkx as nx
from functools import lru_cache

GRAPH_DIR = Path(__file__).parent


def load_graph(path: str | Path) -> nx.DiGraph:
    with open(path) as f:
        data = json.load(f)
    g = nx.DiGraph()
    for node in data["nodes"]:
        g.add_node(node["id"], **node)
    for edge in data["edges"]:
        g.add_edge(edge["from"], edge["to"])
    return g


@lru_cache(maxsize=None)
def get_maths_graph() -> nx.DiGraph:
    return load_graph(GRAPH_DIR / "curriculum_maths.json")


@lru_cache(maxsize=None)
def get_literacy_graph() -> nx.DiGraph:
    return load_graph(GRAPH_DIR / "curriculum_literacy.json")


def get_graph_for_subject(subject: str) -> nx.DiGraph:
    return get_literacy_graph() if subject == "literacy" else get_maths_graph()


def get_all_concept_ids(subject: str = "maths") -> list[str]:
    return list(get_graph_for_subject(subject).nodes())


def get_concept_display_names(subject: str = "maths") -> dict[str, str]:
    g = get_graph_for_subject(subject)
    return {n: g.nodes[n].get("display_name", n) for n in g.nodes()}


def trace_root_cause(concept_id: str, known_gaps: set[str], subject: str = "maths") -> str | None:
    """Walk backwards through prerequisites to find the earliest unmastered ancestor."""
    g = get_graph_for_subject(subject)
    if concept_id not in g:
        return None
    ancestors = nx.ancestors(g, concept_id)
    gap_ancestors = ancestors & known_gaps
    if not gap_ancestors:
        return concept_id
    return min(gap_ancestors, key=lambda n: len(nx.ancestors(g, n)))


def get_prerequisites(concept_id: str, subject: str = "maths") -> list[str]:
    g = get_graph_for_subject(subject)
    if concept_id not in g:
        return []
    return list(g.predecessors(concept_id))
