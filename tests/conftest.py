from __future__ import annotations

from datetime import datetime, timezone

import pytest


@pytest.fixture
def loan_v2_rows():
    return [
        {"column_name": "id", "data_type": "uuid", "is_nullable": False},
        {"column_name": "applicant_id", "data_type": "uuid", "is_nullable": False},
        {"column_name": "credit_score", "data_type": "integer", "is_nullable": False},
        {"column_name": "income", "data_type": "numeric", "is_nullable": False},
        {"column_name": "loan_amount", "data_type": "numeric", "is_nullable": False},
        {"column_name": "status", "data_type": "text", "is_nullable": False},
        {"column_name": "debt_to_income", "data_type": "numeric", "is_nullable": True},
    ]


@pytest.fixture
def loan_v3_rows():
    return [
        {"column_name": "id", "data_type": "uuid", "is_nullable": False},
        {"column_name": "applicant_id", "data_type": "uuid", "is_nullable": False},
        {"column_name": "credit_score", "data_type": "text", "is_nullable": False},
        {"column_name": "loan_amount", "data_type": "numeric", "is_nullable": False},
        {"column_name": "status", "data_type": "text", "is_nullable": False},
        {"column_name": "debt_to_income", "data_type": "numeric", "is_nullable": True},
    ]


@pytest.fixture
def lineage_edges():
    return [
        {"source_node": "loan_applications", "target_node": "stg_loan_applications"},
        {"source_node": "stg_loan_applications", "target_node": "int_credit_features"},
        {"source_node": "stg_loan_applications", "target_node": "int_income_features"},
        {"source_node": "int_credit_features", "target_node": "fct_loan_decisions"},
        {"source_node": "int_income_features", "target_node": "fct_loan_decisions"},
        {"source_node": "fct_loan_decisions", "target_node": "ml_feature_store"},
        {"source_node": "fct_loan_decisions", "target_node": "compliance_audit_view"},
    ]


@pytest.fixture
def pipeline_failures():
    return [
        {
            "job_name": "stg_loan_applications",
            "status": "failed",
            "error_msg": "Column income not found in source table loan_applications",
            "started_at": datetime(2026, 4, 22, 1, 0, tzinfo=timezone.utc),
            "finished_at": datetime(2026, 4, 22, 1, 1, tzinfo=timezone.utc),
        },
        {
            "job_name": "int_credit_features",
            "status": "failed",
            "error_msg": "Cannot cast text to integer for column credit_score",
            "started_at": datetime(2026, 4, 22, 1, 1, 30, tzinfo=timezone.utc),
            "finished_at": datetime(2026, 4, 22, 1, 2, tzinfo=timezone.utc),
        },
        {
            "job_name": "int_income_features",
            "status": "skipped",
            "error_msg": None,
            "started_at": datetime(2026, 4, 22, 1, 2, tzinfo=timezone.utc),
            "finished_at": datetime(2026, 4, 22, 1, 2, 1, tzinfo=timezone.utc),
        },
        {
            "job_name": "fct_loan_decisions",
            "status": "failed",
            "error_msg": "Upstream dependency int_credit_features did not complete successfully",
            "started_at": datetime(2026, 4, 22, 1, 3, tzinfo=timezone.utc),
            "finished_at": datetime(2026, 4, 22, 1, 3, 10, tzinfo=timezone.utc),
        },
    ]

