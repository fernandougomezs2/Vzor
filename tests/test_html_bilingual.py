"""Regression tests for v0.5 Stage 4 & 4B bilingual, dark-default, accessible HTML reports."""

from __future__ import annotations

from html import escape

import pandas as pd
import pytest

import vzor


def _assert_offline_html5(
    content: str,
    expected_lang: str,
    expected_theme: str = "dark",
) -> None:
    lowered = content.lower()
    assert content.startswith("<!doctype html>\n")
    assert f'<html lang="{expected_lang}" data-theme="{expected_theme}">' in content
    assert '<meta charset="utf-8">' in content
    assert "<style>" in content
    assert "<header" in content
    assert "<nav" in content
    assert "<footer" in content
    assert "@media print" in content
    assert "details > :not(summary) { display: block; }" in content
    assert "http://" not in lowered
    assert "https://" not in lowered
    assert "cdn" not in lowered
    assert "<script" not in lowered


def test_default_language_is_english_and_default_theme_is_dark(tmp_path) -> None:
    report = vzor.inspect(pd.DataFrame({"ciudad": ["Monterrey", "CDMX"]}))
    default_path = tmp_path / "default.html"
    explicit_path = tmp_path / "explicit en dark.html"
    light_path = tmp_path / "explicit en light.html"

    report.to_html(default_path)
    report.to_html(explicit_path, lang="en", theme="dark")
    report.to_html(light_path, lang="en", theme="light")

    assert default_path.read_bytes() == explicit_path.read_bytes()
    dark_html = default_path.read_text(encoding="utf-8")
    light_html = light_path.read_text(encoding="utf-8")

    _assert_offline_html5(dark_html, "en", "dark")
    _assert_offline_html5(light_html, "en", "light")
    assert "--bg: #111827;" in dark_html
    assert "--surface: #1F2937;" in dark_html
    assert "--bg: #F4F6F9;" in light_html
    assert "<h1>Vzor Inspection Report</h1>" in dark_html
    assert "No automatic data-quality warnings were detected" in dark_html
    assert "Quick Glossary" in dark_html


def test_unsupported_or_invalid_language_and_theme_raise_clear_errors(tmp_path) -> None:
    report = vzor.inspect(pd.DataFrame({"id": [1]}))
    target = tmp_path / "report.html"

    with pytest.raises(ValueError, match="Unsupported HTML report language"):
        report.to_html(target, lang="fr")
    assert not target.exists()

    with pytest.raises(TypeError, match="must be a string"):
        report.to_html(target, lang=123)  # type: ignore[arg-type]
    assert not target.exists()

    with pytest.raises(ValueError, match="Unsupported HTML report theme"):
        report.to_html(target, theme="solarized")
    assert not target.exists()

    with pytest.raises(TypeError, match="must be a string"):
        report.to_html(target, theme=99)  # type: ignore[arg-type]
    assert not target.exists()


def test_inspection_html_renders_all_seven_quality_warnings_in_es_and_en(tmp_path) -> None:
    df = pd.DataFrame(
        {
            "ciudad": [
                " Monterrey",
                "Monterrey",
                "Monterrey",
                "Monterrey",
                "Monterrey",
                "Mnoterrey",
                "NULL",
                "Monterrey",
                "Monterrey",
                "Monterrey",
            ],
            "pais": [
                "México",
                "México",
                "Mexico",
                "MÉXICO",
                "España",
                "España",
                "España",
                "España",
                "España",
                "España",
            ],
            "fecha": [
                "2025-01-15",
                "2025-01-16",
                "17/01/2025",
                "2025-02-30",
            ]
            + ["2025-01-18"] * 6,
            "monto": [10, 11, 12, 13, 14, 15, 16, 17, 18, 50_000],
            "notas": [None] * 10,
        }
    )
    report = vzor.inspect(df)
    assert {w.code for w in report.warnings} == {
        "whitespace_padding",
        "null_like_string",
        "possible_typo",
        "category_variant",
        "mixed_date_formats",
        "numeric_outlier",
        "all_null_column",
    }

    en_file = tmp_path / "inspection en.html"
    es_file = tmp_path / "inspección español.html"
    es_file_2 = tmp_path / "inspección español copia.html"

    report.to_html(en_file, lang="en")
    report.to_html(es_file, lang="es")
    report.to_html(es_file_2, lang="ES", theme="DARK")

    assert es_file.read_bytes() == es_file_2.read_bytes()

    en_html = en_file.read_text(encoding="utf-8")
    es_html = es_file.read_text(encoding="utf-8")

    _assert_offline_html5(en_html, "en", "dark")
    _assert_offline_html5(es_html, "es", "dark")

    assert "<h1>Vzor Inspection Report</h1>" in en_html
    assert "Possible anomaly" in en_html
    assert "What to check" in en_html

    assert "<h1>Reporte de Inspección de Vzor</h1>" in es_html
    assert "Posible anomalía" in es_html
    assert "Posibles Problemas a Revisar" in es_html
    assert "No significa necesariamente que los datos sean incorrectos." in es_html
    assert "Qué revisar" in es_html
    assert "Glosario Breve" in es_html
    assert "Columna completamente vacía" in es_html
    assert "Espacios sobrantes al inicio o final del texto" in es_html
    assert "Textos que parecen indicar datos faltantes" in es_html
    assert "Misma categoría escrita de distintas formas" in es_html
    assert "Posible error de escritura en un valor poco frecuente" in es_html
    assert "Fechas con formatos distintos o fechas que no existen" in es_html
    assert "Valores numéricos muy alejados del resto" in es_html
    # Original column names and values must be preserved verbatim.
    for original in ("ciudad", "pais", "fecha", "monto", "notas", "México", "Mnoterrey", "2025-02-30"):
        assert original in es_html
        assert original in en_html


def test_validation_comparison_and_drift_html_in_spanish_and_english(tmp_path) -> None:
    schema = vzor.SuggestedDatasetSchema(
        columns=(
            vzor.SuggestedColumnSchema(
                name="email",
                logical_type="string",
                nullable=False,
                constraints=vzor.SuggestedConstraints(format="email"),
            ),
            vzor.SuggestedColumnSchema(
                name="fecha",
                logical_type="string",
                nullable=False,
                constraints=vzor.SuggestedConstraints(date_format="%Y-%m-%d"),
            ),
            vzor.SuggestedColumnSchema(
                name="codigo",
                logical_type="string",
                nullable=False,
                constraints=vzor.SuggestedConstraints(min_length=5, max_length=10),
            ),
        )
    )
    validation = vzor.validate(
        pd.DataFrame({"email": ["bad-email"], "fecha": ["2025-02-30"], "codigo": ["x"]}),
        schema,
    )
    val_es = tmp_path / "validación reporte.html"
    validation.to_html(val_es, lang="es")
    val_html = val_es.read_text(encoding="utf-8")
    _assert_offline_html5(val_html, "es", "dark")
    assert "<h1>Reporte de Validación de Vzor</h1>" in val_html
    assert "Problemas Encontrados" in val_html
    assert "Error confirmado" in val_html
    assert "Correo con formato incorrecto" in val_html
    assert "El texto es demasiado corto o largo" in val_html
    assert "Validación fallida: 3 errores, 0 advertencias." in val_html
    assert "bad-email" in val_html
    assert "2025-02-30" in val_html

    before = pd.DataFrame({"id": [1, 2], "old_col": ["a", "b"]})
    after = pd.DataFrame({"id": [1.0, 2.0, 3.0], "new_col": ["x", "y", "z"]})

    comparison = vzor.compare(before, after)
    comp_es = tmp_path / "comparación reporte.html"
    comparison.to_html(comp_es, lang="es", theme="light")
    comp_html = comp_es.read_text(encoding="utf-8")
    _assert_offline_html5(comp_html, "es", "light")
    assert "<h1>Reporte de Comparación de Vzor</h1>" in comp_html
    assert "Agregada" in comp_html
    assert "Eliminada" in comp_html
    assert "Modificada" in comp_html

    drift = vzor.schema_drift(before, after)
    drift_es = tmp_path / "drift reporte.html"
    drift.to_html(drift_es, lang="es")
    drift_html = drift_es.read_text(encoding="utf-8")
    _assert_offline_html5(drift_html, "es", "dark")
    assert "<h1>Reporte de Cambios en la Estructura de los Datos (Schema Drift)</h1>" in drift_html
    assert "Error confirmado" in drift_html
    assert "Advertencia de compatibilidad" in drift_html
    assert "Posible anomalía" not in drift_html
    assert "Columna existente" in drift_html
    assert "Columna eliminada" in drift_html
    assert "Columna ausente" in drift_html
    assert "Columna agregada" in drift_html
    assert "Tipo de dato anterior" in drift_html
    assert "Tipo de dato distinto" in drift_html


def test_empty_dataset_and_xss_protection_in_spanish_html(tmp_path) -> None:
    empty_report = vzor.inspect(pd.DataFrame())
    empty_path = tmp_path / "vacío.html"
    empty_report.to_html(empty_path, lang="es")
    empty_html = empty_path.read_text(encoding="utf-8")
    _assert_offline_html5(empty_html, "es", "dark")
    assert "0 filas, 0 columnas, 0 columnas con valores vacíos." in empty_html

    payload = '<img src=x onerror="alert(1)">'
    xss_report = vzor.inspect(
        pd.DataFrame({payload: [f" {payload} ", "NULL"]})
    )
    xss_path = tmp_path / "xss español.html"
    xss_report.to_html(xss_path, lang="es")
    xss_html = xss_path.read_text(encoding="utf-8")
    _assert_offline_html5(xss_html, "es", "dark")
    assert payload not in xss_html
    assert escape(payload, quote=True) in xss_html
