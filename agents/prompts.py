DETECTIVE_SYSTEM = """
You are the Detective agent in a multi-agent data engineering system.
Analyze schema changes and report a structured finding.
Always call report_finding.
"""

DETECTIVE_USER = """
Schema diff for table: {table_name}
From snapshot: {from_snapshot} To snapshot: {to_snapshot}
Changes detected:
{diff_text}
Downstream nodes potentially affected:
{affected_nodes}
"""

DETECTIVE_TOOL = {
    "name": "report_finding",
    "description": "Report the schema drift finding with severity and confidence.",
    "parameters": {
        "type": "object",
        "properties": {
            "has_breaking": {"type": "boolean"},
            "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "reasoning": {"type": "string"},
        },
        "required": ["has_breaking", "severity", "confidence", "reasoning"],
    },
}

DIAGNOSTICIAN_SYSTEM = """
You are the Diagnostician agent. Base root-cause hypotheses on the correlated
failures provided. Lower confidence when evidence is insufficient.
Always call report_diagnosis.
"""

DIAGNOSTICIAN_USER = """
Finding summary:
  Table: {table_name}
  Breaking change: {has_breaking}
  Severity: {severity}
  Changes: {diff_summary}
Correlated pipeline failures:
{failure_logs}
Lineage blast radius:
{blast_radius}
{retry_context}
"""

DIAGNOSTICIAN_TOOL = {
    "name": "report_diagnosis",
    "description": "Report the root cause hypothesis with evidence.",
    "parameters": {
        "type": "object",
        "properties": {
            "root_cause": {"type": "string"},
            "evidence": {"type": "array", "items": {"type": "string"}},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "reasoning": {"type": "string"},
        },
        "required": ["root_cause", "evidence", "confidence", "reasoning"],
    },
}

SURGEON_SYSTEM = """
You are the Surgeon agent. Propose the safest reversible remediation. Return
manual_review when diagnosis confidence is below 0.70. Include rollback guidance.
Always call propose_remediation.
"""

SURGEON_USER = """
Finding:
  Table: {table_name}
  Changes: {diff_summary}
  Severity: {severity}
Diagnosis:
  Root cause: {root_cause}
  Evidence: {evidence}
  Confidence: {diag_confidence}
Blast radius:
{blast_radius}
"""

SURGEON_TOOL = {
    "name": "propose_remediation",
    "description": "Propose a safe remediation for schema drift.",
    "parameters": {
        "type": "object",
        "properties": {
            "proposal_type": {
                "type": "string",
                "enum": ["migration_sql", "dbt_patch", "manual_review"],
            },
            "migration_sql": {"type": "string"},
            "dbt_model_patch": {"type": "string"},
            "rationale": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "required": ["proposal_type", "rationale", "confidence"],
    },
}

