"""Mirror the circular graph into Amazon Neptune Analytics (openCypher).

The app answers questions from the in-memory graph, which is small. Neptune
holds the same nodes and edges for exploration in Graph Explorer and for
multi-hop queries such as "everything that changed for this course since a
date". ``statements`` is pure and tested; ``sync`` runs them.

Not yet run against a real graph: check on day 1 with a small sample.
"""

from __future__ import annotations

from .graph import CircularGraph


def statements(graph: CircularGraph) -> list[tuple[str, dict]]:
    """openCypher MERGE statements with parameters, safe to run repeatedly."""
    data = graph.to_cytoscape(None)
    out: list[tuple[str, dict]] = []
    for node in data["nodes"]:
        d = node["data"]
        label = d["kind"] if d["kind"] in {"Circular", "Event", "Cohort"} else "Thing"
        out.append(
            (
                f"MERGE (n:{label} {{`~id`: $id}}) SET n.label = $label",
                {"id": d["id"], "label": d["label"]},
            )
        )
    for edge in data["edges"]:
        d = edge["data"]
        rel = d["rel"] if d["rel"].isidentifier() else "RELATED"
        out.append(
            (
                f"MATCH (a {{`~id`: $src}}), (b {{`~id`: $dst}}) MERGE (a)-[:{rel}]->(b)",
                {"src": d["source"], "dst": d["target"]},
            )
        )
    return out


def sync(graph: CircularGraph, graph_id: str, client=None) -> dict:
    import json

    import boto3

    client = client or boto3.client("neptune-graph")
    stmts = statements(graph)
    for query, params in stmts:
        client.execute_query(
            graphIdentifier=graph_id,
            queryString=query,
            language="OPEN_CYPHER",
            parameters=json.loads(json.dumps(params)),
        )
    return {"statements": len(stmts)}
