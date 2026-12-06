from datetime import datetime, timezone

from ingestion.watermark import max_updated_at


def test_max_updated_at_picks_latest(make_issue):
    issues = [
        make_issue(issue_id=1, updated_at="2024-01-02T00:00:00Z"),
        make_issue(issue_id=2, updated_at="2024-03-01T08:30:00Z"),
        make_issue(issue_id=3, updated_at="2024-02-15T00:00:00Z"),
    ]

    assert max_updated_at(issues) == datetime(2024, 3, 1, 8, 30, tzinfo=timezone.utc)
