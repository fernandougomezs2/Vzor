"""Lightweight, deterministic bilingual (EN/ES) translation catalog for HTML reports.

This module is private presentation infrastructure. It never alters Rust core
results, stable ``VZOR_*`` codes, ``machine_payload``, or column/data values.
"""

from __future__ import annotations

from typing import Any

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "es")
DEFAULT_LANGUAGE: str = "en"


def normalize_language(lang: str) -> str:
    """Validate and normalize a requested HTML report language."""
    if not isinstance(lang, str):
        raise TypeError("HTML report language must be a string")
    normalized = lang.strip().lower()
    if normalized not in SUPPORTED_LANGUAGES:
        supported = ", ".join(SUPPORTED_LANGUAGES)
        raise ValueError(
            f"Unsupported HTML report language: {lang!r}. Supported languages: {supported}"
        )
    return normalized


def tr(lang: str, key: str) -> str:
    """Look up a static UI label in the normalized language catalog."""
    return _CATALOG[lang][key]


def plural(lang: str, count: int, singular_key: str, plural_key: str) -> str:
    """Format a count with grammatically correct singular/plural noun."""
    noun = tr(lang, singular_key if count == 1 else plural_key)
    return f"{count} {noun}"


def format_executive_summary(kind: str, report: Any, lang: str) -> str:
    """Return a deterministic executive summary sentence in the requested language.

    For English (``lang == "en"``), preserves ``report.human_summary`` verbatim
    to maintain exact compatibility with existing report contracts.
    """
    if lang == "en":
        return str(report.human_summary)

    if kind == "inspection":
        rows = plural(lang, report.row_count, "unit_row", "unit_rows")
        cols = plural(lang, report.column_count, "unit_column", "unit_columns")
        nulls = plural(
            lang,
            report.nullable_columns,
            "unit_nullable_column",
            "unit_nullable_columns",
        )
        return f"Inspección completada: {rows}, {cols}, {nulls}."

    if kind == "validation":
        errs = plural(lang, report.error_count, "unit_error", "unit_errors")
        warns = plural(lang, report.warning_count, "unit_warning", "unit_warnings")
        if report.is_valid:
            return f"Validación aprobada: {errs}, {warns}."
        return f"Validación fallida: {errs}, {warns}."

    if kind == "comparison":
        if not report.has_changes:
            return "Comparación completada: no se detectaron cambios entre los dos conjuntos de datos."
        if (
            report.added_columns
            == report.removed_columns
            == report.changed_columns
            == 0
        ):
            text = "Comparación completada: las columnas no cambiaron"
        else:
            added = plural(
                lang,
                report.added_columns,
                "unit_added_column",
                "unit_added_columns",
            )
            removed = plural(
                lang,
                report.removed_columns,
                "unit_removed_column",
                "unit_removed_columns",
            )
            changed = plural(
                lang,
                report.changed_columns,
                "unit_changed_column",
                "unit_changed_columns",
            )
            text = f"Comparación completada: {added}, {removed} y {changed}"
        if report.row_count_changed:
            return (
                f"{text}; la cantidad de filas cambió de "
                f"{report.before_row_count} a {report.after_row_count}."
            )
        return f"{text}."

    if kind == "drift":
        if not report.has_drift:
            return "Revisión estructural aprobada: no se detectaron cambios en la estructura de los datos."
        errs = plural(lang, report.error_count, "unit_error", "unit_errors")
        warns = plural(lang, report.warning_count, "unit_warning", "unit_warnings")
        return f"Cambios estructurales detectados: {errs}, {warns}."

    return str(report.human_summary)


def format_executive_takeaway(kind: str, report: Any, lang: str) -> str:
    """Return a plain-language explanation of what the result means."""
    if kind == "inspection":
        if report.warning_count > 0:
            if lang == "es":
                items = plural(
                    lang,
                    report.warning_count,
                    "unit_possible_issue",
                    "unit_possible_issues",
                )
                return (
                    f"Se encontraron {items} que conviene revisar. "
                    "No significa necesariamente que los datos sean incorrectos. "
                    "Cada aviso indica un hallazgo en una columna; el número de registros afectados se detalla en cada tarjeta."
                )
            items = plural(
                lang,
                report.warning_count,
                "unit_possible_issue",
                "unit_possible_issues",
            )
            return (
                f"Found {items} worth reviewing. "
                "This does not necessarily mean the data is wrong. "
                "Each warning is one column-level finding; exact affected record counts are shown on each card when available."
            )
        return (
            "No se detectaron advertencias automáticas de calidad en este conjunto de datos."
            if lang == "es"
            else "No automatic data-quality warnings were found in this dataset."
        )

    if kind == "validation":
        if not report.is_valid:
            if lang == "es":
                items = plural(lang, report.error_count, "unit_issue", "unit_issues")
                return (
                    f"Se encontraron {items} que incumplen las reglas configuradas. "
                    "Revisa cada tarjeta para ver la columna, la regla esperada y el ejemplo observado."
                )
            items = plural(lang, report.error_count, "unit_issue", "unit_issues")
            return (
                f"Found {items} that violate the configured schema rules. "
                "Review each card below to see the affected column, expected rule, and observed value."
            )
        if report.warning_count > 0:
            if lang == "es":
                warns = plural(lang, report.warning_count, "unit_warning", "unit_warnings")
                return f"Todas las reglas obligatorias se cumplieron, pero se registraron {warns} para revisión."
            warns = plural(lang, report.warning_count, "unit_warning", "unit_warnings")
            return f"All required rules passed, with {warns} to review."
        return (
            "Todos los datos revisados cumplieron con las reglas configuradas."
            if lang == "es"
            else "All checked data satisfied the configured schema rules."
        )

    if kind == "comparison":
        if not report.has_changes:
            return (
                "Los dos conjuntos de datos tienen la misma estructura observada y la misma cantidad de filas."
                if lang == "es"
                else "Both datasets have the same observed structure and row count."
            )
        return (
            "Se compararon ambos conjuntos de datos columna por columna. "
            "Esta vista describe únicamente diferencias factuales sin clasificarlas como errores."
            if lang == "es"
            else "Both datasets were compared column by column. This view reports factual differences only without assigning severity."
        )

    if kind == "drift":
        if not report.has_drift:
            return (
                "La estructura de columnas, tipos de dato y presencia de valores vacíos se mantuvo compatible."
                if lang == "es"
                else "Column names, data types, and nullability remained structurally compatible."
            )
        if report.error_count > 0:
            if lang == "es":
                errs = plural(lang, report.error_count, "unit_error", "unit_errors")
                return (
                    f"Se detectaron {errs} de compatibilidad estructural que pueden afectar procesos que esperan la estructura anterior."
                )
            errs = plural(lang, report.error_count, "unit_error", "unit_errors")
            return (
                f"Detected {errs} that may break downstream processes expecting the previous structure."
            )
        if lang == "es":
            warns = plural(lang, report.warning_count, "unit_warning", "unit_warnings")
            return (
                f"No hay errores bloqueantes, pero se detectaron {warns} de compatibilidad que conviene confirmar."
            )
        warns = plural(lang, report.warning_count, "unit_warning", "unit_warnings")
        return (
            f"No breaking errors were found, but {warns} should be confirmed."
        )

    return ""


def explain_quality_warning(
    lang: str,
    code: str,
    column: str,
    affected_count: int | None,
) -> tuple[str, str, str, str]:
    """Return ``(title, what_found, why_it_matters, what_to_check)``."""
    entry = _QUALITY_EXPLANATIONS[lang].get(code)
    if entry is None:
        if lang == "es":
            return (
                code,
                f"Se detectó una posible anomalía en la columna «{column}».",
                "Conviene revisar los valores observados antes de usar esta columna en cálculos o reglas.",
                "Verifica los ejemplos mostrados para confirmar si corresponden a datos esperados.",
            )
        return (
            code,
            f"A possible data-quality anomaly was observed in column '{column}'.",
            "Review the observed values before relying on this column in downstream analysis.",
            "Inspect the examples shown to confirm whether these values are expected.",
        )

    title, what_tpl, why, check = entry
    if affected_count is not None:
        affected_phrase = plural(lang, affected_count, "unit_record", "unit_records")
    else:
        affected_phrase = tr(lang, "affected_unknown")
    what = what_tpl.format(column=column, affected=affected_phrase)
    return title, what, why, check


def explain_validation_issue(
    lang: str,
    code: str,
    column: str | None,
    expected: Any = None,
) -> tuple[str, str, str, str]:
    """Return ``(title, what_found, why_it_matters, what_to_check)``."""
    col_label = column if column is not None else tr(lang, "dataset_level")
    if code == "invalid_format" and isinstance(expected, str):
        specific = _FORMAT_SPECIFIC_VALIDATION[lang].get(expected)
        if specific is not None:
            title, what_tpl, why, check = specific
            return title, what_tpl.format(column=col_label), why, check

    entry = _VALIDATION_EXPLANATIONS[lang].get(code)
    if entry is None:
        if lang == "es":
            return (
                code,
                f"Se detectó un incumplimiento de regla explícita en «{col_label}».",
                "Esta regla fue configurada explícitamente en el esquema y debe cumplirse para aprobar la validación.",
                "Comprueba el valor observado frente a la regla esperada.",
            )
        return (
            code,
            f"An explicit validation rule failed for '{col_label}'.",
            "This rule was explicitly configured in the schema and must be satisfied for validation to pass.",
            "Compare the observed value against the expected rule.",
        )

    title, what_tpl, why, check = entry
    return title, what_tpl.format(column=col_label), why, check


def explain_drift_issue(
    lang: str,
    code: str,
    severity: str,
    column: str,
) -> tuple[str, str, str, str]:
    """Return ``(title, what_found, why_it_matters, what_to_check)``."""
    key = f"{code}:{severity}" if code == "nullability_changed" else code
    entry = _DRIFT_EXPLANATIONS[lang].get(key) or _DRIFT_EXPLANATIONS[lang].get(code)
    if entry is None:
        if lang == "es":
            return (
                code,
                f"Se detectó un cambio estructural en la columna «{column}».",
                "Los cambios estructurales pueden afectar procesos o validaciones que esperan la estructura anterior.",
                "Confirma si el cambio en esta columna fue intencional.",
            )
        return (
            code,
            f"A structural schema change was detected in column '{column}'.",
            "Structural changes can affect downstream workflows expecting the previous schema.",
            "Confirm whether the change to this column was intentional.",
        )

    title, what_tpl, why, check = entry
    return title, what_tpl.format(column=column), why, check


def drift_before_after(
    lang: str,
    code: str,
    severity: str,
) -> tuple[str, str] | None:
    """Return factual ``(before_label, after_label)`` derived strictly from drift fields."""
    key = f"{code}:{severity}" if code == "nullability_changed" else code
    return _DRIFT_TRANSITIONS[lang].get(key)


def comparison_status_label(lang: str, status: str) -> str:
    """Return a human-readable label for a comparison column status."""
    return _COMPARISON_STATUSES[lang].get(status, status)


def comparison_change_label(lang: str, change: str) -> str:
    """Return a human-readable label for a comparison change code."""
    return _COMPARISON_CHANGES[lang].get(change, change)


def severity_label(lang: str, severity: str, *, context: str) -> str:
    """Return a clear, context-accurate badge label for issue severity."""
    if severity == "error":
        return tr(lang, "badge_confirmed_error")
    if severity == "warning":
        if context == "inspection":
            return tr(lang, "badge_possible_anomaly")
        if context == "drift":
            return tr(lang, "badge_compatibility_warning")
        return tr(lang, "badge_warning")
    return severity


def logical_type_label(lang: str, logical_type: str) -> str:
    """Return a plain-language label for a Vzor logical type."""
    return _LOGICAL_TYPES[lang].get(logical_type, logical_type)


def quality_evidence_label(lang: str, code: str) -> str:
    """Return an accurate evidence label for a quality warning card."""
    if code == "mixed_date_formats":
        return tr(lang, "lbl_evidence_mixed_dates")
    return tr(lang, "lbl_evidence")


def quality_empty_examples_note(lang: str, code: str) -> str:
    """Return a localized evidence note when a warning has no value examples."""
    if code == "all_null_column":
        return tr(lang, "evidence_all_null")
    return tr(lang, "not_applicable")


def glossary_entries(lang: str) -> tuple[tuple[str, str], ...]:
    """Return concise plain-language glossary definitions."""
    return _GLOSSARY[lang]


_CATALOG: dict[str, dict[str, str]] = {
    "en": {
        "brand_tagline": "Deterministic Data Trust Layer",
        "nav_label": "Report sections",
        "title_inspection": "Vzor Inspection Report",
        "subtitle_inspection": "Overview of your dataset structure, summary statistics, and possible quality issues to review.",
        "title_validation": "Vzor Validation Report",
        "subtitle_validation": "Check of your dataset against explicit rules configured in a schema.",
        "title_comparison": "Vzor Comparison Report",
        "subtitle_comparison": "Factual before-and-after differences between two dataset snapshots.",
        "title_drift": "Vzor Schema Drift Report",
        "subtitle_drift": "Changes in dataset structure classified by compatibility impact.",
        "status_ok": "Passed",
        "status_ok_inspection": "No warnings found",
        "status_ok_comparison": "No changes found",
        "status_ok_drift": "Structure compatible",
        "status_warning": "Warnings to review",
        "status_changes": "Changes found",
        "status_error": "Confirmed errors",
        "badge_confirmed_error": "Confirmed error",
        "badge_possible_anomaly": "Possible anomaly",
        "badge_compatibility_warning": "Compatibility warning",
        "badge_warning": "Warning",
        "sec_executive_summary": "Executive Summary",
        "sec_quality_warnings": "Possible Issues to Review",
        "sec_dataset_summary": "Technical Dataset Summary",
        "sec_column_profiles": "Column Overview",
        "sec_observed_schema": "Observed Schema (Technical)",
        "sec_suggested_schema": "Suggested Schema (Technical)",
        "sec_validation_summary": "Technical Validation Summary",
        "sec_validation_issues": "Issues Found",
        "sec_technical_table": "Complete Technical Details",
        "sec_comparison_summary": "Technical Comparison Summary",
        "sec_column_comparisons": "Before vs. After by Column",
        "sec_drift_summary": "Technical Drift Summary",
        "sec_drift_issues": "Structural Changes Found",
        "sec_glossary": "Quick Glossary",
        "kpi_rows": "Rows analyzed",
        "kpi_columns": "Columns analyzed",
        "kpi_nullable_columns": "Columns with empty values",
        "kpi_quality_warnings": "Warnings found",
        "kpi_validation_status": "Validation result",
        "kpi_confirmed_errors": "Confirmed errors",
        "kpi_warnings": "Warnings",
        "kpi_before_rows": "Rows before",
        "kpi_after_rows": "Rows after",
        "kpi_added_columns": "Added columns",
        "kpi_removed_columns": "Removed columns",
        "kpi_changed_columns": "Changed columns",
        "kpi_unchanged_columns": "Unchanged columns",
        "kpi_drift_status": "Structural changes",
        "val_valid": "Passed",
        "val_invalid": "Failed",
        "val_yes": "Yes",
        "val_no": "No",
        "lbl_column": "Column",
        "lbl_affected": "Affected records",
        "lbl_evidence": "Observed example",
        "lbl_evidence_mixed_dates": "Observed examples (formats and values)",
        "evidence_all_null": "All observed records in this column are empty (null).",
        "not_applicable": "N/A",
        "snapshot_absent": "Not present",
        "lbl_expected": "Expected rule",
        "lbl_observed": "Observed value",
        "lbl_why_matters": "Why it deserves attention",
        "lbl_what_to_check": "What to check",
        "lbl_before": "Before",
        "lbl_after": "After",
        "lbl_technical_code": "Technical code",
        "affected_unknown": "affected records",
        "dataset_level": "Dataset",
        "empty_warnings": "No automatic data-quality warnings were detected for this dataset.",
        "empty_validation": "All explicit schema rules passed with zero errors and zero warnings.",
        "empty_drift": "No structural schema changes were detected between the before and after datasets.",
        "empty_table": "No items to display.",
        "col_metric": "Metric",
        "col_value": "Value",
        "col_name": "Column",
        "col_logical_type": "Data type",
        "col_count": "Rows",
        "col_nulls": "Empty (null)",
        "col_unique": "Distinct values",
        "col_numeric_stats": "Numeric summary",
        "col_nullable": "Has nulls",
        "col_range": "Range",
        "col_observed_values": "Observed values",
        "col_numeric_range": "Numeric range",
        "col_allowed_values": "Allowed values",
        "col_explicit_rules": "Explicit rules",
        "col_code": "Code",
        "col_severity": "Severity",
        "col_column": "Column",
        "col_expected": "Expected",
        "col_observed": "Observed",
        "col_status": "Status",
        "col_changes": "Changes",
        "col_before": "Before",
        "col_after": "After",
        "footer_text": "Generated offline by Vzor — deterministic, self-contained HTML report with no external resources.",
        "unit_row": "row",
        "unit_rows": "rows",
        "unit_column": "column",
        "unit_columns": "columns",
        "unit_nullable_column": "column with nulls",
        "unit_nullable_columns": "columns with nulls",
        "unit_warning": "warning",
        "unit_warnings": "warnings",
        "unit_error": "error",
        "unit_errors": "errors",
        "unit_issue": "issue",
        "unit_issues": "issues",
        "unit_possible_issue": "possible issue",
        "unit_possible_issues": "possible issues",
        "unit_added_column": "added column",
        "unit_added_columns": "added columns",
        "unit_removed_column": "removed column",
        "unit_removed_columns": "removed columns",
        "unit_changed_column": "changed column",
        "unit_changed_columns": "changed columns",
        "unit_record": "record",
        "unit_records": "records",
    },
    "es": {
        "brand_tagline": "Capa Determinista de Confianza para Datos",
        "nav_label": "Secciones del reporte",
        "title_inspection": "Reporte de Inspección de Vzor",
        "subtitle_inspection": "Resumen de la estructura de tus datos, estadísticas principales y posibles problemas que conviene revisar.",
        "title_validation": "Reporte de Validación de Vzor",
        "subtitle_validation": "Verificación de tus datos frente a las reglas explícitas configuradas en un esquema.",
        "title_comparison": "Reporte de Comparación de Vzor",
        "subtitle_comparison": "Diferencias factuales entre una versión anterior y una versión posterior de los datos.",
        "title_drift": "Reporte de Cambios en la Estructura de los Datos (Schema Drift)",
        "subtitle_drift": "Cambios en la estructura de los datos clasificados según su impacto de compatibilidad.",
        "status_ok": "Aprobado",
        "status_ok_inspection": "Sin advertencias",
        "status_ok_comparison": "Sin cambios",
        "status_ok_drift": "Estructura compatible",
        "status_warning": "Con advertencias",
        "status_changes": "Cambios detectados",
        "status_error": "Errores confirmados",
        "badge_confirmed_error": "Error confirmado",
        "badge_possible_anomaly": "Posible anomalía",
        "badge_compatibility_warning": "Advertencia de compatibilidad",
        "badge_warning": "Advertencia",
        "sec_executive_summary": "Resumen Ejecutivo",
        "sec_quality_warnings": "Posibles Problemas a Revisar",
        "sec_dataset_summary": "Resumen Técnico del Conjunto de Datos",
        "sec_column_profiles": "Resumen por Columna",
        "sec_observed_schema": "Esquema Observado (Detalle Técnico)",
        "sec_suggested_schema": "Esquema Sugerido (Detalle Técnico)",
        "sec_validation_summary": "Resumen Técnico de Validación",
        "sec_validation_issues": "Problemas Encontrados",
        "sec_technical_table": "Detalle Técnico Completo",
        "sec_comparison_summary": "Resumen Técnico de Comparación",
        "sec_column_comparisons": "Antes y Después por Columna",
        "sec_drift_summary": "Resumen Técnico de Estructura",
        "sec_drift_issues": "Cambios Estructurales Encontrados",
        "sec_glossary": "Glosario Breve",
        "kpi_rows": "Filas analizadas",
        "kpi_columns": "Columnas analizadas",
        "kpi_nullable_columns": "Columnas con valores vacíos",
        "kpi_quality_warnings": "Advertencias encontradas",
        "kpi_validation_status": "Resultado general",
        "kpi_confirmed_errors": "Errores confirmados",
        "kpi_warnings": "Advertencias",
        "kpi_before_rows": "Filas antes",
        "kpi_after_rows": "Filas después",
        "kpi_added_columns": "Columnas agregadas",
        "kpi_removed_columns": "Columnas eliminadas",
        "kpi_changed_columns": "Columnas modificadas",
        "kpi_unchanged_columns": "Columnas sin cambios",
        "kpi_drift_status": "Cambios estructurales",
        "val_valid": "Aprobado",
        "val_invalid": "Con errores",
        "val_yes": "Sí",
        "val_no": "No",
        "lbl_column": "Columna",
        "lbl_affected": "Registros afectados",
        "lbl_evidence": "Ejemplo observado",
        "lbl_evidence_mixed_dates": "Ejemplos observados (formatos y valores)",
        "evidence_all_null": "Todos los registros observados en esta columna están vacíos (nulos).",
        "not_applicable": "No aplica",
        "snapshot_absent": "No existía",
        "lbl_expected": "Regla esperada",
        "lbl_observed": "Valor observado",
        "lbl_why_matters": "Por qué merece atención",
        "lbl_what_to_check": "Qué revisar",
        "lbl_before": "Antes",
        "lbl_after": "Después",
        "lbl_technical_code": "Código técnico",
        "affected_unknown": "registros afectados",
        "dataset_level": "Conjunto de datos",
        "empty_warnings": "No se detectaron advertencias automáticas de calidad en este conjunto de datos.",
        "empty_validation": "Todas las reglas explícitas configuradas se cumplieron sin errores ni advertencias.",
        "empty_drift": "No se detectaron cambios en la estructura entre el conjunto anterior y el posterior.",
        "empty_table": "No hay elementos para mostrar.",
        "col_metric": "Métrica",
        "col_value": "Valor",
        "col_name": "Columna",
        "col_logical_type": "Tipo de dato",
        "col_count": "Registros",
        "col_nulls": "Vacíos (nulos)",
        "col_unique": "Valores distintos",
        "col_numeric_stats": "Resumen numérico",
        "col_nullable": "Tiene vacíos",
        "col_range": "Rango",
        "col_observed_values": "Valores observados",
        "col_numeric_range": "Rango numérico",
        "col_allowed_values": "Valores permitidos",
        "col_explicit_rules": "Reglas explícitas",
        "col_code": "Código",
        "col_severity": "Severidad",
        "col_column": "Columna",
        "col_expected": "Esperado",
        "col_observed": "Observado",
        "col_status": "Estado",
        "col_changes": "Cambios",
        "col_before": "Antes",
        "col_after": "Después",
        "footer_text": "Generado sin conexión por Vzor — reporte HTML autónomo y determinista sin recursos externos.",
        "unit_row": "fila",
        "unit_rows": "filas",
        "unit_column": "columna",
        "unit_columns": "columnas",
        "unit_nullable_column": "columna con valores vacíos",
        "unit_nullable_columns": "columnas con valores vacíos",
        "unit_warning": "advertencia",
        "unit_warnings": "advertencias",
        "unit_error": "error",
        "unit_errors": "errores",
        "unit_issue": "problema",
        "unit_issues": "problemas",
        "unit_possible_issue": "posible problema",
        "unit_possible_issues": "posibles problemas",
        "unit_added_column": "columna agregada",
        "unit_added_columns": "columnas agregadas",
        "unit_removed_column": "columna eliminada",
        "unit_removed_columns": "columnas eliminadas",
        "unit_changed_column": "columna modificada",
        "unit_changed_columns": "columnas modificadas",
        "unit_record": "registro",
        "unit_records": "registros",
    },
}

_QUALITY_EXPLANATIONS: dict[str, dict[str, tuple[str, str, str, str]]] = {
    "en": {
        "all_null_column": (
            "Column is completely empty",
            "Every row ({affected}) in column '{column}' is empty (null).",
            "An entirely empty column may indicate an unpopulated field or missing source data.",
            "Verify whether this column should contain values in the source file.",
        ),
        "whitespace_padding": (
            "Extra spaces at the start or end of text",
            "Column '{column}' has {affected} with leading or trailing spaces.",
            "Hidden spaces can split identical labels into separate groups or cause exact filters to miss matches.",
            "Check if these spaces were introduced during export or manual entry.",
        ),
        "null_like_string": (
            "Text values that look like missing-data placeholders",
            "Column '{column}' has {affected} containing text such as 'NULL' or 'N/A' stored as regular text.",
            "Vzor keeps these as text rather than empty values; if they mean missing data, totals and counts may shift.",
            "Confirm whether these labels represent real text values or missing information.",
        ),
        "category_variant": (
            "Same label written in different ways",
            "Column '{column}' contains values that differ only in capitalization, spacing, or accents ({affected} in less frequent spellings).",
            "Different spellings of the same label can fragment counts and summaries across multiple groups.",
            "Review the examples to check if they refer to the same category.",
        ),
        "possible_typo": (
            "Rare text very similar to a frequent value",
            "Column '{column}' has {affected} with a rare spelling closely resembling a much more common value.",
            "This could be a typing mistake or a distinct valid label.",
            "Check the rare example alongside the frequent value to verify if it is intentional.",
        ),
        "mixed_date_formats": (
            "Mixed date formats or impossible calendar dates",
            "Column '{column}' contains date-like text using conflicting formats or dates that do not exist on the calendar ({affected}). The examples below show sample formats and/or impossible dates observed in the column.",
            "Mixed formats or impossible dates can cause reading errors or swap day and month in other tools.",
            "Verify the date format used by the data source and review the observed samples.",
        ),
        "numeric_outlier": (
            "Unusually high or low numbers",
            "Column '{column}' has {affected} far outside the typical numeric range (conservative 3.0 × IQR bounds).",
            "Extreme values may be valid rare cases or entry mistakes that can skew averages.",
            "Check the listed numbers to confirm whether they are legitimate values.",
        ),
    },
    "es": {
        "all_null_column": (
            "Columna completamente vacía",
            "Todos los registros ({affected}) en la columna «{column}» están vacíos (nulos).",
            "Una columna totalmente vacía puede indicar un campo sin llenar o datos faltantes en el archivo de origen.",
            "Comprueba si esta columna debería tener información en el origen de datos.",
        ),
        "whitespace_padding": (
            "Espacios sobrantes al inicio o final del texto",
            "La columna «{column}» tiene {affected} con espacios extra al principio o al final.",
            "Los espacios invisibles pueden separar etiquetas iguales en grupos distintos o hacer fallar búsquedas exactas.",
            "Revisa si estos espacios se agregaron al capturar o exportar el archivo.",
        ),
        "null_like_string": (
            "Textos que parecen indicar datos faltantes",
            "La columna «{column}» tiene {affected} con textos como «NULL» o «N/A» guardados como texto normal.",
            "Vzor no convierte estos textos en vacíos; si representan datos ausentes, los conteos podrían variar.",
            "Confirma si estos textos significan «sin dato» o si son valores reales.",
        ),
        "category_variant": (
            "Misma categoría escrita de distintas formas",
            "La columna «{column}» contiene valores que solo cambian en mayúsculas, espacios o acentos ({affected} en las formas menos frecuentes).",
            "Escribir la misma categoría de distintas formas divide los totales en varios grupos separados.",
            "Revisa los ejemplos para confirmar si corresponden a la misma categoría.",
        ),
        "possible_typo": (
            "Posible error de escritura en un valor poco frecuente",
            "La columna «{column}» tiene {affected} con un texto poco común muy parecido a otro mucho más frecuente.",
            "Puede tratarse de un error de captura o de una etiqueta válida diferente.",
            "Compara el valor poco frecuente con el más común para confirmar si fue un error de captura.",
        ),
        "mixed_date_formats": (
            "Fechas con formatos distintos o fechas que no existen",
            "La columna «{column}» tiene textos con formato de fecha mezclados o fechas imposibles en el calendario ({affected}). Los ejemplos muestran muestras de los formatos y/o fechas imposibles observados.",
            "Mezclar formatos o incluir fechas inexistentes puede causar errores de lectura o confundir día y mes.",
            "Verifica el formato de fecha del origen y revisa las muestras observadas.",
        ),
        "numeric_outlier": (
            "Valores numéricos muy alejados del resto",
            "La columna «{column}» tiene {affected} muy por encima o por debajo de la mayoría de los demás valores (límites conservadores 3.0 × IQR).",
            "Los valores atípicos pueden ser casos reales excepcionales o errores de captura que alteran promedios.",
            "Comprueba si los números listados corresponden a montos o cantidades reales.",
        ),
    },
}

_FORMAT_SPECIFIC_VALIDATION: dict[str, dict[str, tuple[str, str, str, str]]] = {
    "en": {
        "email": (
            "Invalid email format",
            "Column '{column}' contains a value that does not match the configured email format.",
            "Invalid email syntax can prevent messages or account matching from working.",
            "Check whether the email address was entered correctly (syntax check only).",
        ),
        "uuid": (
            "Invalid UUID format",
            "Column '{column}' contains a value that does not match standard UUID syntax.",
            "Malformed identifiers can break lookups and system integrations.",
            "Check whether the identifier was truncated or typed incorrectly.",
        ),
        "url": (
            "Invalid web address (URL) format",
            "Column '{column}' contains a value that does not match the expected http/https URL format.",
            "Malformed links cannot be opened reliably by downstream tools.",
            "Check whether the address includes http:// or https:// and a valid domain.",
        ),
        "iso_date": (
            "Invalid ISO date format",
            "Column '{column}' contains a value that is not a valid YYYY-MM-DD calendar date.",
            "Invalid dates cannot be parsed reliably for time-based reporting.",
            "Check whether the date uses YYYY-MM-DD and exists on the calendar.",
        ),
        "iso_datetime": (
            "Invalid ISO date-time format",
            "Column '{column}' contains a value that does not match valid ISO date-time syntax.",
            "Invalid timestamps can break chronological ordering or time calculations.",
            "Verify the date, time, and optional timezone format.",
        ),
        "ipv4": (
            "Invalid IPv4 address format",
            "Column '{column}' contains a value that does not match valid IPv4 syntax.",
            "Malformed IP addresses can fail network or security checks.",
            "Verify that the address has four numbers between 0 and 255.",
        ),
        "ipv6": (
            "Invalid IPv6 address format",
            "Column '{column}' contains a value that does not match valid IPv6 syntax.",
            "Malformed IP addresses can fail network or security checks.",
            "Verify the hexadecimal groups and colon separators.",
        ),
    },
    "es": {
        "email": (
            "Correo con formato incorrecto",
            "La columna «{column}» contiene un valor que no cumple el formato de correo configurado.",
            "Un correo mal escrito puede impedir envíos o fallar al vincular registros.",
            "Comprueba si el correo fue capturado correctamente (verificación solo de formato).",
        ),
        "uuid": (
            "Identificador UUID con formato incorrecto",
            "La columna «{column}» contiene un valor que no cumple el formato estándar de UUID.",
            "Un identificador incompleto o mal formado puede romper búsquedas y cruces entre sistemas.",
            "Revisa si el identificador fue truncado o alterado al copiarse.",
        ),
        "url": (
            "Dirección web (URL) con formato incorrecto",
            "La columna «{column}» contiene un valor que no cumple el formato de dirección http o https.",
            "Un enlace mal escrito no podrá abrirse o procesarse correctamente.",
            "Comprueba si la dirección incluye http:// o https:// y un dominio válido.",
        ),
        "iso_date": (
            "Fecha ISO con formato incorrecto",
            "La columna «{column}» contiene un valor que no es una fecha válida en formato AAAA-MM-DD.",
            "Las fechas inválidas impiden ordenar o agrupar información por tiempo.",
            "Verifica que la fecha use AAAA-MM-DD y exista en el calendario.",
        ),
        "iso_datetime": (
            "Fecha y hora ISO con formato incorrecto",
            "La columna «{column}» contiene un valor que no cumple el formato válido de fecha y hora ISO.",
            "Las marcas de tiempo inválidas pueden alterar ordenamientos y cálculos temporales.",
            "Revisa la fecha, la hora y la zona horaria si está presente.",
        ),
        "ipv4": (
            "Dirección IPv4 con formato incorrecto",
            "La columna «{column}» contiene un valor que no cumple el formato de dirección IPv4.",
            "Las direcciones mal formadas pueden fallar en controles de red o auditoría.",
            "Comprueba que tenga cuatro bloques numéricos entre 0 y 255.",
        ),
        "ipv6": (
            "Dirección IPv6 con formato incorrecto",
            "La columna «{column}» contiene un valor que no cumple el formato de dirección IPv6.",
            "Las direcciones mal formadas pueden fallar en controles de red o auditoría.",
            "Comprueba los grupos hexadecimales y los separadores de dos puntos.",
        ),
    },
}

_VALIDATION_EXPLANATIONS: dict[str, dict[str, tuple[str, str, str, str]]] = {
    "en": {
        "missing_column": (
            "Required column is missing",
            "Expected column '{column}' was not found in the dataset.",
            "Processes relying on this column may fail; further checks on this column were skipped.",
            "Check whether the column was removed or renamed in the source file.",
        ),
        "unexpected_column": (
            "Unexpected extra column",
            "Column '{column}' appears in the dataset but is not listed in the schema.",
            "Extra columns can indicate an unannounced change in the data source.",
            "Confirm whether this new column should be added to the schema or excluded upstream.",
        ),
        "type_mismatch": (
            "Data type changed or does not match",
            "Column '{column}' has a different data type than required by the schema.",
            "Type mismatches can break calculations; further checks on this column were stopped.",
            "Compare the expected and observed data types to see why values were read differently.",
        ),
        "null_not_allowed": (
            "Empty values in a required column",
            "Column '{column}' contains empty (null) values, which are not allowed by the schema.",
            "Missing values in required fields can break joins, identifiers, or totals.",
            "Check why empty cells appeared in this required column.",
        ),
        "value_not_allowed": (
            "Value outside the allowed list",
            "Column '{column}' contains a value that is not in the permitted list.",
            "Unrecognized labels can break reports, lookups, or business rules.",
            "Check whether the observed value is a typo or a new valid category.",
        ),
        "range_violation": (
            "Number outside the allowed range",
            "Column '{column}' contains at least one number outside its configured minimum or maximum.",
            "Out-of-range numbers violate the explicit numeric limits configured for this column.",
            "Inspect values in this column to verify whether they exceed expected limits.",
        ),
        "pattern_mismatch": (
            "Text does not match the required pattern",
            "Column '{column}' contains a value that does not match the configured text pattern.",
            "Values that break the pattern may fail code or identifier parsing.",
            "Compare the observed example against the expected pattern.",
        ),
        "invalid_date_format": (
            "Date has wrong format or does not exist",
            "Column '{column}' contains a value that fails the required date format or is an impossible calendar date.",
            "Invalid dates cannot be read reliably in time-based analyses.",
            "Verify that the value follows the expected date format and is a real calendar date.",
        ),
        "invalid_format": (
            "Value does not match the required format",
            "Column '{column}' contains a value that fails the configured syntactic format.",
            "Values that fail syntax validation may break downstream systems.",
            "Compare the observed value with the expected format.",
        ),
        "length_violation": (
            "Text is too short or too long",
            "Column '{column}' contains text outside the configured character length limits.",
            "Text that is too short or too long may be incomplete or get cut off in other systems.",
            "Check the character length of the observed value against the expected limits.",
        ),
    },
    "es": {
        "missing_column": (
            "Falta una columna requerida",
            "La columna esperada «{column}» no se encontró en los datos.",
            "Los procesos que dependen de esta columna pueden fallar; no se evaluaron más reglas sobre ella.",
            "Comprueba si la columna fue eliminada o cambió de nombre en el archivo de origen.",
        ),
        "unexpected_column": (
            "Columna adicional no esperada",
            "La columna «{column}» apareció en los datos pero no está definida en el esquema.",
            "Las columnas nuevas sin aviso pueden indicar cambios inesperados en el origen.",
            "Confirma si esta columna debe incorporarse al esquema o si llegó por error.",
        ),
        "type_mismatch": (
            "Cambió el tipo de dato",
            "La columna «{column}» tiene un tipo de dato distinto al que exige el esquema.",
            "Un tipo distinto puede romper cálculos y fórmulas; se detuvo el resto de reglas en esta columna.",
            "Compara el tipo esperado y el tipo observado para revisar cómo se capturaron los valores.",
        ),
        "null_not_allowed": (
            "Hay valores vacíos en una columna obligatoria",
            "La columna «{column}» contiene valores vacíos (nulos), pero el esquema no los permite.",
            "Los datos faltantes en campos obligatorios pueden invalidar cruces o resultados.",
            "Revisa por qué llegaron registros vacíos en esta columna.",
        ),
        "value_not_allowed": (
            "Valor fuera de la lista permitida",
            "La columna «{column}» contiene un valor que no está en la lista de valores permitidos.",
            "Los valores no reconocidos pueden quedar fuera de reportes o catálogos.",
            "Verifica si el valor observado es un error de captura o una categoría nueva válida.",
        ),
        "range_violation": (
            "Número fuera del rango permitido",
            "La columna «{column}» contiene al menos un número fuera del límite mínimo o máximo configurado.",
            "Los valores fuera de rango incumplen los límites definidos explícitamente.",
            "Revisa los valores extremos de esta columna frente al rango esperado.",
        ),
        "pattern_mismatch": (
            "El texto no cumple el patrón esperado",
            "La columna «{column}» contiene un valor que no coincide con el patrón de texto configurado.",
            "Los códigos o textos fuera de patrón pueden fallar en sistemas que los interpretan.",
            "Compara el ejemplo observado contra el patrón esperado.",
        ),
        "invalid_date_format": (
            "Fecha con formato incorrecto o inexistente",
            "La columna «{column}» contiene un valor que no cumple el formato de fecha configurado o corresponde a una fecha imposible.",
            "Las fechas inválidas no pueden leerse de forma confiable en análisis temporales.",
            "Comprueba si la fecha sigue el formato esperado y existe en el calendario.",
        ),
        "invalid_format": (
            "El valor no cumple el formato configurado",
            "La columna «{column}» contiene un valor que no respeta el formato sintáctico configurado.",
            "Los valores que incumplen el formato esperado pueden fallar en otros procesos.",
            "Compara el ejemplo observado contra el formato esperado.",
        ),
        "length_violation": (
            "El texto es demasiado corto o largo",
            "La columna «{column}» contiene un texto cuya longitud en caracteres incumple los límites configurados.",
            "Un texto demasiado corto puede estar incompleto y uno demasiado largo puede truncarse.",
            "Comprueba la cantidad de caracteres del ejemplo observado frente a los límites configurados.",
        ),
    },
}

_DRIFT_EXPLANATIONS: dict[str, dict[str, tuple[str, str, str, str]]] = {
    "en": {
        "column_removed": (
            "Column was removed",
            "Column '{column}' existed before but is no longer present.",
            "Removing a column is a breaking structural error for processes that expect it.",
            "Confirm whether this column was removed intentionally or renamed upstream.",
        ),
        "column_added": (
            "New column was added",
            "Column '{column}' did not exist before and appeared in the newer dataset.",
            "Adding a column is a compatibility warning so you can confirm whether it was expected.",
            "Verify whether downstream processes or schemas should include this new column.",
        ),
        "logical_type_changed": (
            "Data type changed",
            "Column '{column}' changed its data type between the before and after datasets.",
            "A data type change is a breaking structural error that can cause calculations or imports to fail.",
            "Check why values in this column now have a different type than before.",
        ),
        "nullability_changed:error": (
            "Now contains empty values",
            "Column '{column}' previously had no empty values and now contains nulls.",
            "Introducing empty values into a previously complete column is a breaking structural error.",
            "Check whether empty values are now expected or indicate missing source data.",
        ),
        "nullability_changed:warning": (
            "No longer contains empty values",
            "Column '{column}' previously contained empty values and now has none.",
            "This is a non-breaking compatibility warning indicating stricter data completeness.",
            "No breaking impact is expected; confirm if this reflects an intentional improvement.",
        ),
    },
    "es": {
        "column_removed": (
            "Se eliminó una columna",
            "La columna «{column}» existía antes y ya no aparece en los datos nuevos.",
            "Eliminar una columna es un error de compatibilidad para los procesos que la esperan.",
            "Confirma si la columna se eliminó a propósito o si cambió de nombre en el origen.",
        ),
        "column_added": (
            "Se agregó una columna nueva",
            "La columna «{column}» no existía antes y apareció en los datos nuevos.",
            "Agregar una columna se marca como advertencia de compatibilidad para confirmar si fue intencional.",
            "Verifica si esta nueva columna debe incluirse en tus análisis o esquemas.",
        ),
        "logical_type_changed": (
            "Cambió el tipo de dato",
            "La columna «{column}» cambió de tipo de dato entre la versión anterior y la nueva.",
            "Un cambio de tipo de dato es un error de compatibilidad que puede romper cálculos o cargas.",
            "Revisa por qué los valores de esta columna ahora tienen un tipo diferente.",
        ),
        "nullability_changed:error": (
            "Ahora hay valores vacíos",
            "La columna «{column}» antes no tenía valores vacíos y ahora contiene nulos.",
            "Aparecer valores vacíos donde antes no había es un error de compatibilidad estructural.",
            "Revisa si ahora es válido tener datos vacíos o si faltó información en la carga.",
        ),
        "nullability_changed:warning": (
            "Ya no hay valores vacíos",
            "La columna «{column}» antes tenía valores vacíos y ahora todos los registros tienen dato.",
            "Es una advertencia de compatibilidad no bloqueante que refleja datos más completos.",
            "No suele romper procesos existentes; confirma si responde a una mejora esperada.",
        ),
    },
}

_DRIFT_TRANSITIONS: dict[str, dict[str, tuple[str, str]]] = {
    "en": {
        "column_removed": ("Existing column", "Column removed"),
        "column_added": ("Column absent", "Column added"),
        "logical_type_changed": ("Previous data type", "Different data type"),
        "nullability_changed:error": ("No empty values", "Now contains empty values"),
        "nullability_changed:warning": ("Had empty values", "No empty values now"),
    },
    "es": {
        "column_removed": ("Columna existente", "Columna eliminada"),
        "column_added": ("Columna ausente", "Columna agregada"),
        "logical_type_changed": ("Tipo de dato anterior", "Tipo de dato distinto"),
        "nullability_changed:error": ("Sin valores vacíos", "Ahora contiene valores vacíos"),
        "nullability_changed:warning": ("Con valores vacíos", "Ahora sin valores vacíos"),
    },
}

_COMPARISON_STATUSES: dict[str, dict[str, str]] = {
    "en": {
        "added": "Added",
        "removed": "Removed",
        "changed": "Changed",
        "unchanged": "Unchanged",
    },
    "es": {
        "added": "Agregada",
        "removed": "Eliminada",
        "changed": "Modificada",
        "unchanged": "Sin cambios",
    },
}

_COMPARISON_CHANGES: dict[str, dict[str, str]] = {
    "en": {
        "logical_type_changed": "Data type changed",
        "nullability_changed": "Empty-value presence changed",
        "unique_count_changed": "Distinct value count changed",
        "range_changed": "Numeric range changed",
        "observed_values_changed": "Observed values changed",
    },
    "es": {
        "logical_type_changed": "Cambió el tipo de dato",
        "nullability_changed": "Cambió la presencia de valores vacíos",
        "unique_count_changed": "Cambió la cantidad de valores distintos",
        "range_changed": "Cambió el rango numérico",
        "observed_values_changed": "Cambiaron los valores observados",
    },
}

_LOGICAL_TYPES: dict[str, dict[str, str]] = {
    "en": {
        "integer": "Integer",
        "float": "Decimal number",
        "boolean": "Boolean",
        "string": "Text",
        "datetime": "Date and time",
        "categorical": "Categorical",
        "unknown": "Undetermined type",
    },
    "es": {
        "integer": "Número entero",
        "float": "Número decimal",
        "boolean": "Booleano",
        "string": "Texto",
        "datetime": "Fecha y hora",
        "categorical": "Categórico",
        "unknown": "Tipo no determinado",
    },
}

_GLOSSARY: dict[str, tuple[tuple[str, str], ...]] = {
    "en": (
        ("Confirmed error", "A verified violation of an explicit schema rule or a breaking structural change."),
        ("Warning", "A situation worth reviewing that is not necessarily an error in your data."),
        ("Null value", "An empty or missing value in a cell."),
        ("Outlier", "A number far away from most other values in the same column."),
        ("Schema", "The expected structure, data types, and explicit rules for a dataset."),
    ),
    "es": (
        ("Error confirmado", "Incumplimiento verificable de una regla explícita o cambio estructural incompatible."),
        ("Advertencia", "Situación que merece revisión, pero no significa necesariamente que el dato sea incorrecto."),
        ("Valor nulo", "Dato vacío o ausente en una celda."),
        ("Valor atípico", "Número muy alejado de la mayoría de los demás valores de la misma columna."),
        ("Esquema", "Estructura, tipos de dato y reglas esperadas para un conjunto de datos."),
    ),
}
