"""Stage 5 regression tests: HTML comprehension fixes, CLI --html integration, robustness, and pandas/Polars equivalence."""

from __future__ import annotations

import json

import pandas as pd
import pytest

import vzor
from vzor.cli import main


def test_html_fix_1_no_english_detail_leak_in_spanish_all_null_warning(tmp_path) -> None:
    report = vzor.inspect(pd.DataFrame({"notas": pd.Series([None] * 10, dtype=object)}))
    out = tmp_path / "notas_es.html"
    report.to_html(out, lang="es")
    html = out.read_text(encoding="utf-8")

    # Structured Rust detail remains unchanged on the model.
    assert report.warnings[0].detail == "All 10 rows in column 'notas' are null."
    # Spanish HTML must not leak the raw English detail sentence.
    assert "All 10 rows in column" not in html
    assert "Todos los registros observados en esta columna están vacíos (nulos)." in html


def test_html_fix_2_friendly_typed_values_and_literal_none_distinction(tmp_path) -> None:
    df = pd.DataFrame(
        {
            "entero": [1, 2, 3],
            "decimal": [1.5, 2.5, 3.5],
            "texto": ["None", "hola", "mundo"],
            "vacia": pd.Series([None, None, None], dtype=object),
        }
    )
    report = vzor.inspect(df)
    out = tmp_path / "tipos_es.html"
    report.to_html(out, lang="es")
    html = out.read_text(encoding="utf-8")

    assert "Número entero" in html
    assert "Número decimal" in html
    assert "Texto" in html
    assert "Tipo no determinado" in html
    assert "No aplica" in html
    # Literal string "None" in column data is preserved inside observed_values verbatim.
    assert "None" in html


def test_html_fix_3_comparison_snapshots_and_spanish_grammar(tmp_path) -> None:
    before = pd.DataFrame(
        {
            "id": [1, 2, 3],
            "region": ["Norte", "Sur", "Norte"],
            "legacy": ["a", "b", "c"],
        }
    )
    after = pd.DataFrame(
        {
            "id": [1.0, 2.0, 3.0, 4.0],
            "region": ["Norte", "Sur", None, "Oeste"],
            "canal": ["web", "app", "web", "app"],
        }
    )
    report = vzor.compare(before, after)
    out = tmp_path / "comp_es.html"
    report.to_html(out, lang="es")
    html = out.read_text(encoding="utf-8")

    assert "1 columna agregada, 1 columna eliminada y 2 columnas modificadas" in html
    assert '<dl class="snapshot-list">' in html
    assert "No existía" in html
    assert "logical_type=integer" in html


def test_html_fix_4_mixed_date_formats_uses_neutral_evidence_label(tmp_path) -> None:
    df = pd.DataFrame({"fecha": ["2025-01-15", "2025-01-16", "17/01/2025", "2025-02-30"]})
    report = vzor.inspect(df)
    es_path = tmp_path / "fechas_es.html"
    en_path = tmp_path / "fechas_en.html"
    report.to_html(es_path, lang="es")
    report.to_html(en_path, lang="en")

    es_html = es_path.read_text(encoding="utf-8")
    en_html = en_path.read_text(encoding="utf-8")
    assert "Ejemplos observados (formatos y valores)" in es_html
    assert "Observed examples (formats and values)" in en_html
    assert "2025-01-15" in es_html
    assert "2025-02-30" in es_html


def test_cli_html_integration_across_all_four_commands(tmp_path, capsys) -> None:
    before_csv = tmp_path / "before.csv"
    after_csv = tmp_path / "after.csv"
    before_csv.write_text("id,email,old_col\n1,ana@example.com,a\n2,bad-email,b\n", encoding="utf-8")
    after_csv.write_text("id,email,new_col\n1.5,ana@example.com,x\n2.5,bad-email,y\n", encoding="utf-8")

    schema_json = tmp_path / "schema.json"
    schema_json.write_text(
        json.dumps(
            {
                "format_version": 1,
                "schema": {
                    "columns": [
                        {
                            "name": "id",
                            "logical_type": "integer",
                            "nullable": False,
                            "constraints": {"numeric_range": None, "allowed_values": None},
                        },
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
                            "name": "old_col",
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

    # 1. inspect --html --lang es --theme light
    ins_html = tmp_path / "ins reporte.html"
    assert main(["inspect", str(before_csv), "--html", str(ins_html), "--lang", "es", "--theme", "light"]) == 0
    cap = capsys.readouterr()
    assert cap.err == ""
    assert json.loads(cap.out)["output_version"] == 1
    assert '<html lang="es" data-theme="light">' in ins_html.read_text(encoding="utf-8")

    # 2. validate --html (exit 1 on validation failure, stdout pure JSON, HTML created)
    val_html = tmp_path / "val reporte.html"
    assert main(["validate", str(before_csv), "--schema", str(schema_json), "--html", str(val_html), "--lang", "es"]) == 1
    cap = capsys.readouterr()
    assert cap.err == ""
    assert json.loads(cap.out)["machine_payload"]["is_valid"] is False
    assert "Correo con formato incorrecto" in val_html.read_text(encoding="utf-8")

    # 3. compare --html (exit 1 on changes)
    comp_html = tmp_path / "comp reporte.html"
    assert main(["compare", str(before_csv), str(after_csv), "--html", str(comp_html), "--lang", "es"]) == 1
    cap = capsys.readouterr()
    assert cap.err == ""
    assert json.loads(cap.out)["machine_payload"]["has_changes"] is True
    assert "<h1>Reporte de Comparación de Vzor</h1>" in comp_html.read_text(encoding="utf-8")

    # 4. drift --html (exit 1 on drift)
    drift_html = tmp_path / "drift reporte.html"
    assert main(["drift", str(before_csv), str(after_csv), "--html", str(drift_html), "--lang", "es"]) == 1
    cap = capsys.readouterr()
    assert cap.err == ""
    assert json.loads(cap.out)["machine_payload"]["has_drift"] is True
    assert "Advertencia de compatibilidad" in drift_html.read_text(encoding="utf-8")


def test_cli_html_error_handling_and_lang_without_html(tmp_path, capsys) -> None:
    csv_path = tmp_path / "data.csv"
    csv_path.write_text("id\n1\n", encoding="utf-8")

    # --lang without --html -> exit 2, empty stdout, clear stderr
    assert main(["inspect", str(csv_path), "--lang", "es"]) == 2
    cap = capsys.readouterr()
    assert cap.out == ""
    assert "--html" in cap.err

    # --theme without --html -> exit 2, empty stdout
    assert main(["inspect", str(csv_path), "--theme", "light"]) == 2
    cap = capsys.readouterr()
    assert cap.out == ""
    assert "--html" in cap.err

    # Missing parent directory for --html -> exit 2, empty stdout
    missing = tmp_path / "no_such_dir" / "out.html"
    assert main(["inspect", str(csv_path), "--html", str(missing)]) == 2
    cap = capsys.readouterr()
    assert cap.out == ""
    assert "output directory not found" in cap.err


def test_robustness_long_values_and_unusual_column_names(tmp_path) -> None:
    long_text = "x" * 5_000
    df = pd.DataFrame(
        {
            "col con espacios & <tags> 'quotes'": [long_text, f" {long_text} "],
            "🚀_unicode_名称": [1, 2],
        }
    )
    report = vzor.inspect(df)
    out = tmp_path / "robustez ñoño.html"
    report.to_html(out, lang="es")
    html = out.read_text(encoding="utf-8")
    assert "<tags>" not in html
    assert "&lt;tags&gt;" in html
    assert "🚀_unicode_名称" in html


def test_full_seven_function_pandas_and_polars_equivalence() -> None:
    pl = pytest.importorskip("polars")

    before_data = {
        "id": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        "ciudad": [" Monterrey", "Monterrey", "Monterrey", "Monterrey", "Monterrey", "Mnoterrey", "NULL", "Monterrey", "Monterrey", "Monterrey"],
        "monto": [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 50_000.0],
        "activo": [True, False, True, False, True, False, True, False, True, False],
    }
    after_data = {
        "id": [1, 2, 3, 4, 5],
        "ciudad": ["Monterrey", "CDMX", None, "Monterrey", "CDMX"],
        "nuevo": ["a", "b", "c", "d", "e"],
    }

    pd_before, pl_before = pd.DataFrame(before_data), pl.DataFrame(before_data)
    pd_after, pl_after = pd.DataFrame(after_data), pl.DataFrame(after_data)

    assert vzor.profile(pd_before) == vzor.profile(pl_before)
    assert vzor.observed_schema(pd_before) == vzor.observed_schema(pl_before)
    assert vzor.suggest_schema(pd_before) == vzor.suggest_schema(pl_before)
    assert vzor.inspect(pd_before) == vzor.inspect(pl_before)
    assert vzor.validate(pd_before, vzor.suggest_schema(pd_before)) == vzor.validate(
        pl_before, vzor.suggest_schema(pl_before)
    )
    assert vzor.compare(pd_before, pd_after) == vzor.compare(pl_before, pl_after)
    assert vzor.schema_drift(pd_before, pd_after) == vzor.schema_drift(pl_before, pl_after)
