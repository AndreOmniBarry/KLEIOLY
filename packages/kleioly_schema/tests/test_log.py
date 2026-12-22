from kleioly_schema import effective_events


def test_effective_events_drops_rejected_and_superseded() -> None:
    events = [
        {"event_id": "a", "status": "confirmed"},
        {"event_id": "b", "status": "needs_review"},
        {"event_id": "c", "status": "rejected"},
        {"event_id": "d", "status": "confirmed", "supersedes": "b"},
        {"event_id": "e", "status": "confirmed", "source": "human"},
    ]
    assert [e["event_id"] for e in effective_events(iter(events))] == ["a", "d", "e"]
    assert effective_events([]) == []
