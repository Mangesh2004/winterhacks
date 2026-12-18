from datetime import date

from notice_map.graph import CircularGraph
from notice_map.resolve import resolve_for_cohort
from notice_map.schema import Cohort, CohortSpec, Topic

from .conftest import ev, make


def test_cohort_spec_matching(priya):
    assert CohortSpec().covers(priya)
    assert CohortSpec(programme="B.E.", pattern="2019", semesters=[7]).covers(priya)
    assert CohortSpec(branch="Computer").covers(priya)
    assert not CohortSpec(pattern="2024").covers(priya)
    assert not CohortSpec(semesters=[5]).covers(priya)
    assert not CohortSpec(branch="Mechanical").covers(priya)
    assert not CohortSpec(programme="BCom").covers(priya)


def test_latest_version_follows_supersedes(graph):
    chain = graph.latest_version("260-2026")
    assert chain.latest.number == "270/2026"
    assert [c.number for c in chain.chain] == ["260/2026", "270/2026"]
    assert not chain.is_latest
    assert graph.latest_version("270-2026").is_latest


def test_latest_version_survives_a_cycle():
    a = make("a", "1/2026", date(2026, 1, 1), "A", [], supersedes=["2/2026"])
    b = make("b", "2/2026", date(2026, 1, 2), "B", [], supersedes=["1/2026"])
    g = CircularGraph([a, b])
    assert g.latest_version("a").latest.key in {"a", "b"}


def test_priya_sees_postponed_exam_date(graph, priya):
    m = resolve_for_cohort(graph, priya, today=date(2026, 12, 18))
    exams = next(i for i in m.items if i.topic == Topic.EXAM_SCHEDULE)
    assert [s.circular.number for s in exams.current] == ["296/2026"]
    assert exams.current[0].event.new_date == date(2027, 1, 5)
    assert [s.circular.number for s in exams.history] == ["250/2026"]
    assert exams.status(date(2026, 12, 18)) == "upcoming"


def test_2024_pattern_circular_does_not_apply_to_2019_student(graph, priya):
    m = resolve_for_cohort(graph, priya, today=date(2026, 12, 18))
    assert "280-2026" not in m.circular_keys()


def test_explicitly_replaced_deadline_shows_as_history(graph, priya):
    m = resolve_for_cohort(graph, priya, today=date(2026, 12, 18))
    form = next(i for i in m.items if i.topic == Topic.EXAM_FORM)
    assert [s.circular.number for s in form.current] == ["270/2026"]
    assert form.history[0].circular.number == "260/2026"
    assert form.history[0].replaced_by.number == "270/2026"
    assert form.status(date(2026, 12, 1)) == "open"
    assert form.status(date(2026, 12, 18)) == "closed"


def test_fake_warnings_reach_every_student(graph):
    anyone = Cohort(programme="BCom", pattern="2024", semester=3)
    m = resolve_for_cohort(graph, anyone, today=date(2026, 12, 18))
    assert [s.event.id for s in m.fake_warnings] == ["fake#1"]


def test_same_day_disagreement_is_a_conflict(corpus, priya):
    clash = make(
        "297-2026",
        "297/2026",
        date(2026, 12, 16),
        "Revised B.E. Sem 7 schedule",
        [
            ev(
                "297#1",
                "rescheduled",
                Topic.EXAM_SCHEDULE,
                old=date(2026, 12, 22),
                new=date(2027, 1, 8),
            )
        ],
    )
    # Same day, both apply, different dates, and neither replaces the other.
    clash.events[0].applies_to = [CohortSpec(programme="BE", pattern="2019", semesters=[7])]
    clash_graph = CircularGraph(corpus + [clash])
    m = resolve_for_cohort(clash_graph, priya, today=date(2026, 12, 18))
    exams = next(i for i in m.items if i.topic == Topic.EXAM_SCHEDULE)
    assert exams.current == []
    assert {s.circular.number for s in exams.conflicts} == {"296/2026", "297/2026"}
    assert exams.status(date(2026, 12, 18)) == "conflict"


def test_facts_only_include_current_conflicting_and_warning_events(graph, priya):
    facts = resolve_for_cohort(graph, priya, today=date(2026, 12, 18)).facts()
    assert set(facts) == {"296#1", "270#1", "fake#1"}
    assert facts["296#1"]["new_date"] == "2027-01-05"
    assert facts["296#1"]["circular_number"] == "296/2026"


def test_cytoscape_export_has_supersedes_edge(graph):
    data = graph.to_cytoscape()
    rels = {(e["data"]["source"], e["data"]["target"], e["data"]["rel"]) for e in data["edges"]}
    assert ("c:270-2026", "c:260-2026", "SUPERSEDES") in rels


def test_real_cancel_then_reheld_chain_does_not_swallow_other_exams(priya):
    """Shaped on SPPU circulars 783/2026 and 793/2026 (Oct 2026), plus an unrelated exam."""
    scheduled = make(
        "tt-be",
        "700/2026",
        date(2026, 10, 1),
        "Winter 2026 timetable",
        [ev("tt#1", "scheduled", Topic.EXAM_SCHEDULE, new=date(2026, 10, 23))],
    )
    cancelled = make(
        "783-2026",
        "783/2026",
        date(2026, 10, 19),
        "Exams of 23.10.2026 cancelled; new date by separate circular",
        [ev("783#1", "cancelled", Topic.EXAM_SCHEDULE, old=date(2026, 10, 23))],
    )
    reheld = make(
        "793-2026",
        "793/2026",
        date(2026, 10, 21),
        "Cancelled exams of 23.10.2026 to be held on 01.11.2026",
        [
            ev(
                "793#1",
                "rescheduled",
                Topic.EXAM_SCHEDULE,
                old=date(2026, 10, 23),
                new=date(2026, 11, 1),
            )
        ],
        cites=["783/2026"],
    )
    other = make(
        "me-diss",
        "810/2026",
        date(2026, 11, 4),
        "M.E. dissertation exam, winter 2026",
        [ev("me#1", "scheduled", Topic.EXAM_SCHEDULE, new=date(2026, 12, 10))],
    )
    g = CircularGraph([scheduled, cancelled, reheld, other])
    m = resolve_for_cohort(g, priya, today=date(2026, 11, 5))
    exams = [i for i in m.items if i.topic == Topic.EXAM_SCHEDULE]
    by_current = {i.current[0].circular.number: i for i in exams}
    assert set(by_current) == {"793/2026", "810/2026"}
    chain = [s.circular.number for s in by_current["793/2026"].history]
    assert chain == ["700/2026", "783/2026"]
    assert by_current["793/2026"].current[0].event.new_date == date(2026, 11, 1)
    assert by_current["810/2026"].history == []


def test_map_as_of_a_past_date_ignores_later_circulars(graph, priya):
    m = resolve_for_cohort(graph, priya, today=date(2026, 11, 22))
    exams = next(i for i in m.items if i.topic == Topic.EXAM_SCHEDULE)
    # 296/2026 (16 Dec) did not exist yet, so the original 22 Dec date stands.
    assert [s.circular.number for s in exams.current] == ["250/2026"]
    assert exams.current[0].event.new_date == date(2026, 12, 22)
    assert [s.event.id for s in m.fake_warnings] == ["fake#1"]
    early = resolve_for_cohort(graph, priya, today=date(2026, 11, 15))
    assert early.fake_warnings == []
