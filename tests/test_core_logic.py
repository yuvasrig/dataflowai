from __future__ import annotations

from datetime import datetime, timezone

from services.diff import diff_snapshots
from services.dry_run import validate_migration_sql
from services.lineage import downstream_bfs
from services.pipeline_logs import filter_failures_in_window


def test_diff_identifies_breaking_v2_to_v3(loan_v2_rows, loan_v3_rows):
    diff = diff_snapshots("loan_applications", "v2", "v3", loan_v2_rows, loan_v3_rows)
    changes = {(item.column_name, item.change_type) for item in diff.changes}
    assert ("income", "dropped") in changes
    assert ("credit_score", "type_changed") in changes
    assert diff.has_breaking is True


def test_lineage_traversal_is_bfs_and_not_hardcoded(lineage_edges):
    assert downstream_bfs("loan_applications", lineage_edges) == [
        "stg_loan_applications",
        "int_credit_features",
        "int_income_features",
        "fct_loan_decisions",
        "ml_feature_store",
        "compliance_audit_view",
    ]
    custom_edges = [
        {"source_node": "source_a", "target_node": "model_b"},
        {"source_node": "model_b", "target_node": "model_c"},
    ]
    assert downstream_bfs("source_a", custom_edges) == ["model_b", "model_c"]


def test_pipeline_window_returns_expected_rows(pipeline_failures):
    rows = filter_failures_in_window(
        pipeline_failures,
        datetime(2026, 4, 22, 0, 0, tzinfo=timezone.utc),
        datetime(2026, 4, 22, 2, 0, tzinfo=timezone.utc),
    )
    assert len(rows) == 4


def test_dry_run_validator_allows_reversible_cast_and_blocks_drop():
    allowed = validate_migration_sql(
        "ALTER TABLE loan_applications ALTER COLUMN credit_score "
        "TYPE integer USING credit_score::integer;\n"
        "-- ROLLBACK SQL: ALTER TABLE loan_applications ALTER COLUMN credit_score "
        "TYPE text USING credit_score::text;"
    )
    blocked = validate_migration_sql("DROP TABLE loan_applications; -- rollback")
    assert allowed.passed is True
    assert blocked.passed is False
