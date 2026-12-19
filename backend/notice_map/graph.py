"""The circular graph.

Nodes are circulars, events and cohorts. Edges record how they relate:

    (newer:Circular)-[:SUPERSEDES]->(older:Circular)
    (Circular)-[:CITES]->(Circular)
    (Circular)-[:ANNOUNCES]->(Event)
    (Event)-[:APPLIES_TO]->(CohortSpec)
    (newer:Event)-[:UPDATES]->(older:Event)   e.g. a postponement of a scheduled exam

This in-memory version (networkx) is the reference implementation and the
fallback. The same nodes and edges are exported for Amazon Neptune Analytics.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import networkx as nx

from .normalize import circular_sort_key
from .schema import Circular, Event


def _circular_label(c: Circular) -> str:
    if c.number:
        return c.number
    if c.issued_on:
        return f"Notice of {c.issued_on:%d %b %Y}"
    return c.subject[:40]


def _event_label(e: Event) -> str:
    """A short readable name, e.g. 'Exam schedule rescheduled → 26 Nov'."""
    text = f"{e.topic.value.replace('_', ' ').capitalize()} {e.type.value.replace('_', ' ')}"
    return f"{text} → {e.new_date:%d %b}" if e.new_date else text


def recency(c: Circular) -> tuple[date, tuple[int, int]]:
    """Order circulars by issue date, then by serial number within the same day."""
    return (c.issued_on or date.min, circular_sort_key(c.number))


def updates(newer: Event, nc: Circular, older: Event, oc: Circular) -> bool:
    """Does ``newer`` (from circular ``nc``) change the thing ``older`` announced?

    Same topic, compatible session and overlapping cohorts are required. Then
    either the newer circular names the older one (supersedes or cites it), or
    the newer event moves the date the older event set or moved.
    """
    if newer.topic != older.topic:
        return False
    if newer.session and older.session and newer.session != older.session:
        return False
    if not any(a.overlaps(b) for a in newer.applies_to for b in older.applies_to):
        return False
    if oc.number and (oc.number in nc.supersedes or oc.number in nc.cites):
        return True
    return newer.old_date is not None and newer.old_date in {older.new_date, older.old_date}


@dataclass
class VersionChain:
    """Where a circular sits in its chain of replacements."""

    latest: Circular
    chain: list[Circular] = field(default_factory=list)  # from the given circular to latest
    competing_heads: list[Circular] = field(default_factory=list)

    @property
    def is_latest(self) -> bool:
        return len(self.chain) <= 1

    @property
    def has_conflict(self) -> bool:
        return len(self.competing_heads) > 1


class CircularGraph:
    def __init__(self, circulars: list[Circular] | None = None) -> None:
        self.g = nx.MultiDiGraph()
        self._by_key: dict[str, Circular] = {}
        self._by_number: dict[str, str] = {}
        for c in circulars or []:
            self.add(c)

    # ----- building -------------------------------------------------------------
    def add(self, c: Circular) -> None:
        if not c.is_official:
            raise ValueError("Only official circulars belong in the graph")
        self._by_key[c.key] = c
        if c.number:
            self._by_number[c.number] = c.key
        self.g.add_node(f"c:{c.key}", kind="Circular", label=_circular_label(c))
        for e in c.events:
            self.g.add_node(f"e:{e.id}", kind="Event", label=_event_label(e))
            self.g.add_edge(f"c:{c.key}", f"e:{e.id}", rel="ANNOUNCES")
            for spec in e.applies_to:
                self.g.add_node(f"k:{spec.key()}", kind="Cohort", label=spec.describe())
                self.g.add_edge(f"e:{e.id}", f"k:{spec.key()}", rel="APPLIES_TO")
        self._link_references()

    def _link_references(self) -> None:
        """(Re)draw derived edges; references can arrive before their targets."""
        for u, v, k, d in list(self.g.edges(keys=True, data=True)):
            if d.get("rel") in {"SUPERSEDES", "CITES", "UPDATES"}:
                self.g.remove_edge(u, v, k)
        for c in self._by_key.values():
            for rel, refs in (("SUPERSEDES", c.supersedes), ("CITES", c.cites)):
                for number in refs:
                    target = self._by_number.get(number)
                    if target and target != c.key:
                        self.g.add_edge(f"c:{c.key}", f"c:{target}", rel=rel)
        events = self.events()
        for newer, nc in events:
            for older, oc in events:
                if (
                    nc.key != oc.key
                    and recency(nc) >= recency(oc)
                    and updates(newer, nc, older, oc)
                ):
                    self.g.add_edge(f"e:{newer.id}", f"e:{older.id}", rel="UPDATES")

    # ----- lookups --------------------------------------------------------------
    def circulars(self) -> list[Circular]:
        return list(self._by_key.values())

    def as_of(self, day: date) -> CircularGraph:
        """The graph as a student would have seen it on ``day``: later circulars removed."""
        kept = [c for c in self._by_key.values() if c.issued_on is None or c.issued_on <= day]
        if len(kept) == len(self._by_key):
            return self
        return CircularGraph(kept)

    def get(self, key: str) -> Circular | None:
        return self._by_key.get(key)

    def by_number(self, number: str | None) -> Circular | None:
        key = self._by_number.get(number or "")
        return self._by_key.get(key) if key else None

    def superseded_by(self, key: str) -> list[Circular]:
        node = f"c:{key}"
        if node not in self.g:
            return []
        newer = [u for u, _, d in self.g.in_edges(node, data=True) if d.get("rel") == "SUPERSEDES"]
        return [self._by_key[n[2:]] for n in newer]

    def is_superseded(self, key: str) -> bool:
        return bool(self.superseded_by(key))

    def latest_version(self, key: str) -> VersionChain:
        """Follow SUPERSEDES edges to the newest version of ``key``."""
        start = self._by_key[key]
        heads: list[Circular] = []
        paths: dict[str, list[Circular]] = {key: [start]}
        frontier = [start]
        seen = {key}
        while frontier:
            current = frontier.pop()
            newer = self.superseded_by(current.key)
            unseen = [n for n in newer if n.key not in seen]
            if not unseen:
                # No newer version, or only a cycle back to circulars already
                # visited (bad extraction): treat this one as a head.
                heads.append(current)
                continue
            for n in unseen:
                seen.add(n.key)
                paths[n.key] = paths[current.key] + [n]
                frontier.append(n)
        heads.sort(key=recency)
        latest = heads[-1]
        return VersionChain(latest=latest, chain=paths[latest.key], competing_heads=heads)

    def events(self) -> list[tuple[Event, Circular]]:
        return [(e, c) for c in self._by_key.values() for e in c.events]

    def event_groups(self, event_ids: set[str]) -> list[set[str]]:
        """Group events that are linked by UPDATES edges (connected components)."""
        sub = nx.Graph()
        sub.add_nodes_from(event_ids)
        for u, v, d in self.g.edges(data=True):
            if d.get("rel") == "UPDATES" and u[2:] in event_ids and v[2:] in event_ids:
                sub.add_edge(u[2:], v[2:])
        return [set(c) for c in nx.connected_components(sub)]

    # ----- export ---------------------------------------------------------------
    def to_cytoscape(self, keys: set[str] | None = None) -> dict:
        """Nodes and edges for the web app's graph view (cytoscape.js format)."""
        nodes, edges = [], []
        allowed = None
        if keys is not None:
            allowed = {f"c:{k}" for k in keys}
            for k in keys:
                node = f"c:{k}"
                if node in self.g:
                    allowed.update(self.g.successors(node))
            allowed.update(
                v for u in list(allowed) if u.startswith("e:") for v in self.g.successors(u)
            )
        for n, d in self.g.nodes(data=True):
            if allowed is None or n in allowed:
                nodes.append({"data": {"id": n, "kind": d["kind"], "label": d["label"]}})
        for u, v, d in self.g.edges(data=True):
            if allowed is None or (u in allowed and v in allowed):
                edges.append({"data": {"source": u, "target": v, "rel": d["rel"]}})
        return {"nodes": nodes, "edges": edges}
