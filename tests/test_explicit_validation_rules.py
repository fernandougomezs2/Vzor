"""Regression tests for v0.5 Stage 2 explicit opt-in validation rules."""

from __future__ import annotations

import json
import time

import pandas as pd
import pytest

import vzor
from vzor.agent_output import VALIDATION_STABLE_CODES, build_agent_output
from vzor.cli import main


def _single_column_schema(
    name: str,
    logical_type: str,
    *,
    nullable: bool = True,
    **constraint_kwargs,
) -> vzor.SuggestedDatasetSchema:
    return vzor.SuggestedDatasetSchema(
        columns=(
            vzor.SuggestedColumnSchema(
                name=name,
                logical_type=logical_type,
                nullable=nullable,
                constraints=vzor.SuggestedConstraints(**constraint_kwargs),
            ),
        )
    )


def test_suggest_schema_never_enables_explicit_rules_automatically() -> None:
    df = pd.DataFrame(
        {
            "email": ["ana@example.com", "luis@example.com"],
            "date": ["2025-01-01", "2025-01-02"],
            "code": ["ABC-123", "DEF-456"],
        }
    )

    schema = vzor.suggest_schema(df)

    for col in schema.columns:
        assert col.constraints.pattern is None
        assert col.constraints.date_format is None
        assert col.constraints.format is None
        assert col.constraints.min_length is None
        assert col.constraints.max_length is None


def test_pattern_mismatch_valid_invalid_and_unicode() -> None:
    schema = _single_column_schema("region", "string", pattern=r"^\p{L}+-\d{2}$")

    valid = vzor.validate(
        pd.DataFrame({"region": ["México-01", "Niñez-99", None]}),
        schema,
    )
    assert valid.is_valid
    assert valid.issues == ()

    invalid = vzor.validate(
        pd.DataFrame({"region": ["México-01", "bad_code", "also_bad"]}),
        schema,
    )
    assert not invalid.is_valid
    assert invalid.error_count == 1
    assert invalid.issues[0].code == "pattern_mismatch"
    assert invalid.issues[0].severity == "error"
    assert invalid.issues[0].column == "region"
    assert invalid.issues[0].expected == r"^\p{L}+-\d{2}$"
    assert invalid.issues[0].observed == "bad_code"


def test_invalid_regex_pattern_raises_clear_value_error_without_panicking() -> None:
    schema = _single_column_schema("code", "string", pattern="[unclosed")

    with pytest.raises(ValueError, match="invalid regex pattern"):
        vzor.validate(pd.DataFrame({"code": ["abc"]}), schema)


def test_invalid_date_format_leap_years_and_impossible_dates() -> None:
    schema = _single_column_schema("event_date", "string", date_format="%Y-%m-%d")

    valid = vzor.validate(
        pd.DataFrame({"event_date": ["2024-02-29", "2000-02-29", "2025-12-31", None]}),
        schema,
    )
    assert valid.is_valid

    for bad_date in ("2025-02-29", "2025-02-30", "1900-02-29", "2025-04-31", "2025-13-01"):
        report = vzor.validate(pd.DataFrame({"event_date": [bad_date]}), schema)
        assert not report.is_valid, f"expected {bad_date} to fail"
        assert report.issues[0].code == "invalid_date_format"
        assert report.issues[0].expected == "%Y-%m-%d"
        assert report.issues[0].observed == bad_date

    dmy_schema = _single_column_schema("d", "string", date_format="%d/%m/%Y")
    assert vzor.validate(pd.DataFrame({"d": ["29/02/2024"]}), dmy_schema).is_valid
    assert not vzor.validate(pd.DataFrame({"d": ["29/02/2025"]}), dmy_schema).is_valid


def test_invalid_format_named_formats_and_unknown_format_rejection() -> None:
    cases = [
        ("email", ["ana.perez@example.com", None], "not-an-email"),
        ("uuid", ["550e8400-e29b-41d4-a716-446655440000"], "not-a-uuid"),
        ("iso_date", ["2024-02-29"], "2025-02-30"),
        ("iso_datetime", ["2024-02-29T10:20:30Z", "2024-02-29T10:20:30.500-06:00"], "2025-02-30T10:20:30Z"),
        ("url", ["https://example.com/a?b=1", "http://localhost:8080"], "ftp://example.com"),
        ("ipv4", ["192.168.0.1"], "999.1.1.1"),
        ("ipv6", ["2001:db8::1"], "2001:db8:::1"),
    ]
    for fmt, valid_values, invalid_value in cases:
        schema = _single_column_schema("v", "string", format=fmt)
        assert vzor.validate(pd.DataFrame({"v": valid_values}), schema).is_valid
        report = vzor.validate(pd.DataFrame({"v": [invalid_value]}), schema)
        assert not report.is_valid
        assert report.issues[0].code == "invalid_format"
        assert report.issues[0].expected == fmt
        assert report.issues[0].observed == invalid_value

    with pytest.raises(ValueError, match="unsupported format"):
        vzor.validate(
            pd.DataFrame({"v": ["abc"]}),
            _single_column_schema("v", "string", format="nonexistent_format"),
        )

    with pytest.raises(ValueError, match="unsupported date_format"):
        vzor.validate(
            pd.DataFrame({"v": ["2025-01-01"]}),
            _single_column_schema("v", "string", date_format="%Y.%m.%d"),
        )


def test_length_violation_uses_unicode_chars_not_bytes_and_validates_bounds() -> None:
    schema = _single_column_schema("name", "string", min_length=6, max_length=6)
    # "México" is 6 Unicode characters (7 UTF-8 bytes).
    assert vzor.validate(pd.DataFrame({"name": ["México", None]}), schema).is_valid

    emoji_schema = _single_column_schema("icon", "string", min_length=1, max_length=2)
    # "🦀" is 1 Unicode character (4 UTF-8 bytes).
    assert vzor.validate(pd.DataFrame({"icon": ["🦀", "🦀🎉"]}), emoji_schema).is_valid
    too_long = vzor.validate(pd.DataFrame({"icon": ["🦀🎉🚀"]}), emoji_schema)
    assert not too_long.is_valid
    assert too_long.issues[0].code == "length_violation"
    assert too_long.issues[0].expected == "min_length=1, max_length=2"
    assert too_long.issues[0].observed == "🦀🎉🚀"

    # Incompatible logical types are ignored safely.
    int_schema = _single_column_schema("n", "integer", min_length=5, max_length=10)
    assert vzor.validate(pd.DataFrame({"n": [1, 2, 3]}), int_schema).is_valid

    # Invalid bounds rejected before scanning.
    with pytest.raises(ValueError, match="min_length"):
        vzor.validate(
            pd.DataFrame({"name": ["abc"]}),
            _single_column_schema("name", "string", min_length=10, max_length=3),
        )
    with pytest.raises(ValueError, match="non-negative"):
        vzor.validate(
            pd.DataFrame({"name": ["abc"]}),
            _single_column_schema("name", "string", min_length=-1),
        )
    with pytest.raises(TypeError, match="non-negative integer"):
        vzor.validate(
            pd.DataFrame({"name": ["abc"]}),
            _single_column_schema("name", "string", min_length=True),
        )


def test_deterministic_issue_order_across_all_rules() -> None:
    schema = vzor.SuggestedDatasetSchema(
        columns=(
            vzor.SuggestedColumnSchema(
                name="field",
                logical_type="string",
                nullable=False,
                constraints=vzor.SuggestedConstraints(
                    allowed_values=("2024-02-29",),
                    min_length=10,
                    max_length=10,
                    pattern=r"^\d{4}-\d{2}-\d{2}$",
                    date_format="%Y-%m-%d",
                    format="email",
                ),
            ),
        )
    )
    df = pd.DataFrame({"field": [None, "short"], "extra": [1, 2]})

    first = vzor.validate(df, schema)
    second = vzor.validate(df, schema)

    assert first == second
    assert [issue.code for issue in first.issues] == [
        "null_not_allowed",
        "value_not_allowed",
        "length_violation",
        "pattern_mismatch",
        "invalid_date_format",
        "invalid_format",
        "unexpected_column",
    ]
    assert first.error_count == 7
    assert first.warning_count == 0


def test_pandas_and_polars_equivalence_for_explicit_rules() -> None:
    pl = pytest.importorskip("polars")

    data = {
        "email": ["ana@example.com", "bad-email", None],
        "date": ["2024-02-29", "2025-02-30", None],
        "code": ["México", "x", None],
    }
    schema = vzor.SuggestedDatasetSchema(
        columns=(
            vzor.SuggestedColumnSchema(
                name="email",
                logical_type="string",
                nullable=True,
                constraints=vzor.SuggestedConstraints(format="email"),
            ),
            vzor.SuggestedColumnSchema(
                name="date",
                logical_type="string",
                nullable=True,
                constraints=vzor.SuggestedConstraints(date_format="%Y-%m-%d"),
            ),
            vzor.SuggestedColumnSchema(
                name="code",
                logical_type="string",
                nullable=True,
                constraints=vzor.SuggestedConstraints(
                    min_length=3,
                    max_length=6,
                    pattern=r"^\p{L}+$",
                ),
            ),
        )
    )

    pandas_report = vzor.validate(pd.DataFrame(data), schema)
    polars_report = vzor.validate(pl.DataFrame(data), schema)

    assert pandas_report == polars_report
    assert [issue.code for issue in pandas_report.issues] == [
        "invalid_format",
        "invalid_date_format",
        "length_violation",
    ]


def test_cli_validate_with_legacy_v1_and_explicit_v1_schema_json(tmp_path, capsys) -> None:
    dataset = tmp_path / "data.csv"
    dataset.write_text(
        "email,event_date,tag\n"
        "ana@example.com,2024-02-29,México\n"
        "bad,2025-02-30,x\n",
        encoding="utf-8",
    )

    # 1. Legacy v1 schema without new fields still loads and validates cleanly.
    legacy_schema = tmp_path / "legacy.json"
    legacy_schema.write_text(
        json.dumps(
            {
                "format_version": 1,
                "schema": {
                    "columns": [
                        {
                            "name": "email",
                            "logical_type": "string",
                            "nullable": False,
                            "constraints": {"numeric_range": None, "allowed_values": None},
                        },
                        {
                            "name": "event_date",
                            "logical_type": "string",
                            "nullable": False,
                            "constraints": {"numeric_range": None, "allowed_values": None},
                        },
                        {
                            "name": "tag",
                            "logical_type": "string",
                            "nullable": False,
                            "constraints": {"numeric_range": None, "allowed_values": None},
                        },
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
    assert main(["validate", str(dataset), "--schema", str(legacy_schema)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["machine_payload"]["is_valid"] is True

    # 2. Explicit v1 schema triggers new stable codes under output_version = 1.
    explicit_schema = tmp_path / "explicit.json"
    explicit_schema.write_text(
        json.dumps(
            {
                "format_version": 1,
                "schema": {
                    "columns": [
                        {
                            "name": "email",
                            "logical_type": "string",
                            "nullable": False,
                            "constraints": {
                                "numeric_range": None,
                                "allowed_values": None,
                                "format": "email",
                            },
                        },
                        {
                            "name": "event_date",
                            "logical_type": "string",
                            "nullable": False,
                            "constraints": {
                                "numeric_range": None,
                                "allowed_values": None,
                                "date_format": "%Y-%m-%d",
                            },
                        },
                        {
                            "name": "tag",
                            "logical_type": "string",
                            "nullable": False,
                            "constraints": {
                                "numeric_range": None,
                                "allowed_values": None,
                                "min_length": 3,
                                "pattern": r"^\p{L}{3,}$",
                            },
                        },
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
    assert main(["validate", str(dataset), "--schema", str(explicit_schema)]) == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    envelope = json.loads(captured.out)
    assert envelope["output_version"] == 1
    issues = envelope["machine_payload"]["issues"]
    assert [(i["code"], i["stable_code"]) for i in issues] == [
        ("invalid_format", "VZOR_VALIDATION_INVALID_FORMAT"),
        ("invalid_date_format", "VZOR_VALIDATION_INVALID_DATE_FORMAT"),
        ("length_violation", "VZOR_VALIDATION_LENGTH_VIOLATION"),
        ("pattern_mismatch", "VZOR_VALIDATION_PATTERN_MISMATCH"),
    ]

    # 3. Invalid config in schema JSON exits with code 2 and empty stdout.
    bad_schema = tmp_path / "bad.json"
    bad_schema.write_text(
        json.dumps(
            {
                "format_version": 1,
                "schema": {
                    "columns": [
                        {
                            "name": "email",
                            "logical_type": "string",
                            "nullable": False,
                            "constraints": {
                                "numeric_range": None,
                                "allowed_values": None,
                                "pattern": "[broken",
                            },
                        }
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
    assert main(["validate", str(dataset), "--schema", str(bad_schema)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "invalid regex pattern" in captured.err


def test_agent_output_registers_all_new_validation_stable_codes() -> None:
    new_codes = {
        "pattern_mismatch": "VZOR_VALIDATION_PATTERN_MISMATCH",
        "invalid_date_format": "VZOR_VALIDATION_INVALID_DATE_FORMAT",
        "invalid_format": "VZOR_VALIDATION_INVALID_FORMAT",
        "length_violation": "VZOR_VALIDATION_LENGTH_VIOLATION",
    }
    for code, stable in new_codes.items():
        assert VALIDATION_STABLE_CODES[code] == stable

    output = build_agent_output(
        "validation",
        {
            "is_valid": False,
            "error_count": 4,
            "warning_count": 0,
            "issues": [
                {
                    "code": code,
                    "severity": "error",
                    "column": "c",
                    "expected": "spec",
                    "observed": "val",
                }
                for code in new_codes
            ],
        },
    )
    assert [i["stable_code"] for i in output["machine_payload"]["issues"]] == list(
        new_codes.values()
    )


def test_large_input_explicit_validation_stays_fast_and_bounded() -> None:
    n = 100_000
    df = pd.DataFrame(
        {
            "email": ["user@example.com"] * (n - 1) + ["invalid-at-end"],
            "date": ["2024-02-29"] * n,
            "code": ["ABC-1234"] * n,
        }
    )
    schema = vzor.SuggestedDatasetSchema(
        columns=(
            vzor.SuggestedColumnSchema(
                name="email",
                logical_type="string",
                nullable=False,
                constraints=vzor.SuggestedConstraints(format="email"),
            ),
            vzor.SuggestedColumnSchema(
                name="date",
                logical_type="string",
                nullable=False,
                constraints=vzor.SuggestedConstraints(date_format="%Y-%m-%d"),
            ),
            vzor.SuggestedColumnSchema(
                name="code",
                logical_type="string",
                nullable=False,
                constraints=vzor.SuggestedConstraints(
                    pattern=r"^[A-Z]{3}-\d{4}$",
                    min_length=8,
                    max_length=8,
                ),
            ),
        )
    )

    start = time.perf_counter()
    report = vzor.validate(df, schema)
    elapsed = time.perf_counter() - start

    assert not report.is_valid
    assert report.error_count == 1
    assert report.issues[0].code == "invalid_format"
    assert report.issues[0].observed == "invalid-at-end"
    assert elapsed < 10.0
