"""Regression tests for v0.5 Stage 3 conservative anomaly detection in vzor.inspect()."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
import json
import time

import pandas as pd
import pytest

import vzor
from vzor.agent_output import QUALITY_STABLE_CODES
from vzor.cli import main
from vzor.inspection import QualityWarning


def test_all_null_column_warning_on_non_empty_only() -> None:
    non_empty = vzor.inspect(
        pd.DataFrame({"empty_notes": pd.Series([None, None, None], dtype=object)})
    )
    assert non_empty.has_warnings
    assert non_empty.warning_count == 1
    warning = non_empty.warnings[0]
    assert isinstance(warning, QualityWarning)
    assert warning.code == "all_null_column"
    assert warning.severity == "warning"
    assert warning.column == "empty_notes"
    assert warning.affected_count == 3
    assert warning.examples == ()

    with pytest.raises(FrozenInstanceError):
        warning.code = "other"

    empty_df = vzor.inspect(pd.DataFrame({"empty_notes": pd.Series(dtype="string")}))
    assert not empty_df.has_warnings
    assert empty_df.warning_count == 0


def test_whitespace_padding_and_null_like_string_preserve_non_null_semantics() -> None:
    df = pd.DataFrame(
        {
            "city": [" Monterrey", "CDMX ", "NULL", "N/A", "nulo", "", None],
        }
    )
    report = vzor.inspect(df)

    # Null-like strings MUST remain non-null strings in profile and observed_schema.
    assert report.profile.column("city").null_count == 1
    assert [w.code for w in report.warnings] == [
        "whitespace_padding",
        "null_like_string",
    ]
    assert all(w.severity == "warning" for w in report.warnings)
    assert report.warnings[0].affected_count == 2
    assert report.warnings[0].examples == (" Monterrey", "CDMX ")
    assert report.warnings[1].affected_count == 3
    assert report.warnings[1].examples == ("NULL", "N/A", "nulo")


def test_category_variant_detects_case_whitespace_and_unicode_accents() -> None:
    df = pd.DataFrame(
        {
            "pais": ["México", "México", "Mexico", "MÉXICO", "España", "Espana"],
        }
    )
    report = vzor.inspect(df)

    assert [w.code for w in report.warnings] == ["category_variant"]
    warning = report.warnings[0]
    assert warning.severity == "warning"
    assert warning.column == "pais"
    assert warning.affected_count == 3
    assert len(warning.examples) == 2


def test_possible_typo_detects_rare_misspelling_without_flagging_variants() -> None:
    df = pd.DataFrame(
        {
            "region": ["Norte", "Norte", "Norte", "Norte", "Norte", "Nrote"],
        }
    )
    report = vzor.inspect(df)

    assert [w.code for w in report.warnings] == ["possible_typo"]
    warning = report.warnings[0]
    assert warning.severity == "warning"
    assert warning.affected_count == 1
    assert warning.examples == ("Nrote (~Norte)",)


def test_mixed_date_formats_and_impossible_dates() -> None:
    df = pd.DataFrame(
        {
            "fecha": ["2025-01-15", "2025-01-16", "17/01/2025", "2025-02-30"],
        }
    )
    report = vzor.inspect(df)

    assert [w.code for w in report.warnings] == ["mixed_date_formats"]
    warning = report.warnings[0]
    assert warning.severity == "warning"
    assert warning.affected_count == 2
    assert "2025-02-30" in warning.examples


def test_numeric_outlier_conservative_iqr_fence() -> None:
    values = list(range(1, 20)) + [100_000]
    report = vzor.inspect(pd.DataFrame({"monto": values}))

    assert [w.code for w in report.warnings] == ["numeric_outlier"]
    warning = report.warnings[0]
    assert warning.severity == "warning"
    assert warning.affected_count == 1
    assert warning.examples == ("100000",)


def test_known_false_positives_produce_no_warnings() -> None:
    df = pd.DataFrame(
        {
            # Identifiers with digits should never be flagged as typos.
            "sku": ["SKU-1001"] * 5 + ["SKU-1002", "SKU-1003"] * 5,
            # Short uppercase currency codes should never be flagged as typos.
            "currency": ["MXN"] * 10 + ["USD"] * 4 + ["EUR"],
            # Balanced distinct words should not be flagged as typos.
            "direction": ["east"] * 7 + ["west"] * 8,
            # Consistent slash dates (ambiguous + DMY) are not mixed formats.
            "fecha": ["05/06/2025", "15/06/2025", "20/06/2025"] * 5,
            # Binary / zero-IQR numeric column should not trigger outliers.
            "flag": [0] * 14 + [1],
            # Clean normal numeric range without extreme outliers.
            "score": list(range(10, 25)),
        }
    )
    report = vzor.inspect(df)

    assert report.warnings == ()
    assert not report.has_warnings
    assert report.warning_count == 0


def test_small_and_high_cardinality_columns_respect_guardrails() -> None:
    # Small numeric column (< 10 rows) should not flag outliers.
    small = vzor.inspect(pd.DataFrame({"x": [1.0, 2.0, 3.0, 99999.0]}))
    assert not small.has_warnings

    # High-cardinality (> 50 distinct) UUID-like strings should skip text similarity cleanly.
    ids = [f"id-{index:04d}" for index in range(200)]
    high_card = vzor.inspect(pd.DataFrame({"record_id": ids}))
    assert not high_card.has_warnings


def test_pandas_and_polars_equivalence_and_determinism() -> None:
    pl = pytest.importorskip("polars")

    data = {
        "region": ["Norte", "Norte", "Norte", "Norte", "Norte", "Nrote", " Norte", "NULL", "Norte", "Norte"],
        "monto": [10, 11, 12, 13, 14, 15, 16, 17, 18, 50_000],
        "vacia": [None] * 10,
    }
    pandas_first = vzor.inspect(pd.DataFrame(data))
    pandas_second = vzor.inspect(pd.DataFrame(data))
    polars_report = vzor.inspect(pl.DataFrame(data))

    assert pandas_first == pandas_second
    assert pandas_first == polars_report
    assert pandas_first.warning_count >= 4
    assert all(w.severity == "warning" for w in pandas_first.warnings)


def test_cli_inspect_emits_quality_stable_codes_under_output_version_1(tmp_path, capsys) -> None:
    dataset = tmp_path / "quality.csv"
    dataset.write_text(
        "city,fecha\n"
        " Monterrey,2025-01-15\n"
        "Monterrey,2025-01-16\n"
        "NULL,17/01/2025\n",
        encoding="utf-8",
    )

    assert main(["inspect", str(dataset)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    envelope = json.loads(captured.out)

    assert envelope["output_version"] == 1
    assert envelope["kind"] == "inspection"
    warnings = envelope["machine_payload"]["warnings"]
    assert len(warnings) >= 3
    for warning in warnings:
        assert warning["severity"] == "warning"
        assert warning["stable_code"] == QUALITY_STABLE_CODES[warning["code"]]


def test_validate_is_unaffected_by_inspection_warnings_and_repr_stays_bounded() -> None:
    df = pd.DataFrame(
        {
            f"col_{i}": [" padded"] * 3 for i in range(7)
        }
    )
    inspection = vzor.inspect(df)
    assert inspection.warning_count == 7
    text = repr(inspection)
    assert "warnings:" in text
    assert "... 2 more items" in text

    schema = vzor.suggest_schema(df)
    validation = vzor.validate(df, schema)
    assert validation.is_valid
    assert validation.issues == ()


def test_large_input_inspection_stays_fast_and_bounds_examples() -> None:
    n = 100_000
    df = pd.DataFrame(
        {
            "user_id": [f"usr_{i}" for i in range(n)],
            "city": [" Monterrey", "CDMX ", "Guadalajara ", " Puebla", "Mérida ", "Tijuana "]
            * (n // 6)
            + ["Monterrey"] * (n % 6),
            "amount": [100.0 + (i % 20) for i in range(n - 3)] + [1_000_000.0, 2_000_000.0, 3_000_000.0],
        }
    )

    start = time.perf_counter()
    report = vzor.inspect(df)
    elapsed = time.perf_counter() - start

    codes = {w.code: w for w in report.warnings}
    assert "whitespace_padding" in codes
    assert len(codes["whitespace_padding"].examples) == 5
    assert "numeric_outlier" in codes
    assert codes["numeric_outlier"].affected_count == 3
    assert elapsed < 10.0
