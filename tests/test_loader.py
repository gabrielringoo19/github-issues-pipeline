from datetime import datetime, timezone

from ingestion.loader import strip_null_chars, to_row


def test_to_row_marks_issue_as_not_pull_request(make_issue):
    row = to_row("duckdb/duckdb", make_issue(issue_id=5, number=42))

    issue_id, repo, number, is_pr, updated_at, payload = row
    assert (issue_id, repo, number, is_pr) == (5, "duckdb/duckdb", 42, False)
    assert payload.obj["title"] == "Issue 42"


def test_to_row_marks_pull_request(make_issue):
    row = to_row("duckdb/duckdb", make_issue(is_pr=True))

    assert row[3] is True


def test_to_row_parses_updated_at_as_utc(make_issue):
    row = to_row("duckdb/duckdb", make_issue(updated_at="2024-05-01T12:00:00Z"))

    assert row[4] == datetime(2024, 5, 1, 12, 0, tzinfo=timezone.utc)


def test_to_row_strips_null_chars_from_payload(make_issue):
    row = to_row("duckdb/duckdb", make_issue(body="select 'a\x00b'"))

    assert row[5].obj["body"] == "select 'ab'"


def test_strip_null_chars_handles_nested_values():
    value = {"a": "x\x00y", "b": [{"c": "\x00z"}, 1, None], "d": True}

    assert strip_null_chars(value) == {"a": "xy", "b": [{"c": "z"}, 1, None], "d": True}
