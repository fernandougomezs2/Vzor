"""Deterministic, self-contained, bilingual HTML5 rendering for public Vzor reports."""

from __future__ import annotations

from dataclasses import fields
from html import escape
import os
from pathlib import Path
import tempfile
from typing import Any, Iterable

from ._i18n import (
    DEFAULT_LANGUAGE,
    comparison_change_label,
    comparison_status_label,
    drift_before_after,
    explain_drift_issue,
    explain_quality_warning,
    explain_validation_issue,
    format_executive_summary,
    format_executive_takeaway,
    glossary_entries,
    logical_type_label,
    normalize_language,
    plural,
    quality_empty_examples_note,
    quality_evidence_label,
    severity_label,
    tr,
)

SUPPORTED_THEMES: tuple[str, ...] = ("dark", "light")
DEFAULT_THEME: str = "dark"


def normalize_theme(theme: str) -> str:
    """Validate and normalize a requested HTML report visual theme."""
    if not isinstance(theme, str):
        raise TypeError("HTML report theme must be a string")
    normalized = theme.strip().lower()
    if normalized not in SUPPORTED_THEMES:
        supported = ", ".join(SUPPORTED_THEMES)
        raise ValueError(
            f"Unsupported HTML report theme: {theme!r}. Supported themes: {supported}"
        )
    return normalized


_DARK_VARS = """:root {
  --bg: #111827;
  --surface: #1F2937;
  --surface-alt: #263244;
  --border: #374151;
  --text: #E5E7EB;
  --text-muted: #B6C2D1;
  --heading: #F3F4F6;
  --brand: #60A5FA;
  --header-bg: linear-gradient(135deg, #162336 0%, #1E324D 100%);
  --header-border: #2F4666;
  --header-text: #F3F4F6;
  --header-muted: #CBD5E1;
  --code-bg: #141C2B;
  --code-fg: #BFDBFE;
  --table-head-bg: #263244;
  --table-zebra: #1A2434;
  --pill-neutral-bg: #2B394E;
  --pill-neutral-fg: #DBEAFE;
  --ok-bg: #132A22;
  --ok-fg: #86EFAC;
  --ok-border: #1F513D;
  --warn-bg: #2C2211;
  --warn-fg: #FCD34D;
  --warn-border: #6B4E16;
  --err-bg: #2E1619;
  --err-fg: #FCA5A5;
  --err-border: #7F2932;
  --info-bg: #16263A;
  --info-fg: #93C5FD;
  --info-border: #2A4A72;
  --radius: 10px;
}"""

_LIGHT_VARS = """:root {
  --bg: #F4F6F9;
  --surface: #FFFFFF;
  --surface-alt: #F8FAFC;
  --border: #D8E0EA;
  --text: #162230;
  --text-muted: #4E5F73;
  --heading: #0F2D4A;
  --brand: #1D5FA3;
  --header-bg: linear-gradient(135deg, #0F2D4A 0%, #194775 100%);
  --header-border: #194775;
  --header-text: #F8FAFC;
  --header-muted: #D8E6F5;
  --code-bg: #EEF3F8;
  --code-fg: #1E3A5F;
  --table-head-bg: #EDF2F7;
  --table-zebra: #F8FAFC;
  --pill-neutral-bg: #EDF2F7;
  --pill-neutral-fg: #0F2D4A;
  --ok-bg: #E7F5EC;
  --ok-fg: #126130;
  --ok-border: #9BD3AE;
  --warn-bg: #FFF6E0;
  --warn-fg: #854D0E;
  --warn-border: #F0C973;
  --err-bg: #FDECEC;
  --err-fg: #9B1C1C;
  --err-border: #F1A6A6;
  --info-bg: #E8F1FB;
  --info-fg: #164E87;
  --info-border: #A5C6EB;
  --radius: 10px;
}"""

_BASE_STYLE = """* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
}
main {
  max-width: 1180px;
  margin: 0 auto;
  padding: 28px 20px 56px;
}
.report-header {
  background: var(--header-bg);
  color: var(--header-text);
  border: 1px solid var(--header-border);
  border-radius: var(--radius);
  padding: 24px 28px;
}
.brand-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.brand-mark {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}
.brand-badge {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 6px;
  background: rgba(96, 165, 250, 0.16);
  border: 1px solid rgba(96, 165, 250, 0.45);
  color: var(--header-text);
  font-weight: 700;
  letter-spacing: 0.08em;
  font-size: 0.78rem;
}
.brand-tagline {
  font-size: 0.86rem;
  color: var(--header-muted);
}
.report-header h1 {
  margin: 0 0 6px;
  font-size: 1.72rem;
  line-height: 1.25;
  color: var(--header-text);
}
.report-subtitle {
  margin: 0;
  font-size: 0.96rem;
  color: var(--header-muted);
}
.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 600;
  border: 1px solid transparent;
  white-space: nowrap;
}
.status-ok { background: var(--ok-bg); color: var(--ok-fg); border-color: var(--ok-border); }
.status-warn { background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-border); }
.status-err { background: var(--err-bg); color: var(--err-fg); border-color: var(--err-border); }
.status-info { background: var(--info-bg); color: var(--info-fg); border-color: var(--info-border); }
.toc {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 18px 0 24px;
  padding: 12px 14px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
.toc a {
  color: var(--brand);
  text-decoration: none;
  font-size: 0.88rem;
  font-weight: 500;
  padding: 5px 10px;
  border-radius: 6px;
}
.toc a:hover, .toc a:focus {
  background: var(--info-bg);
  text-decoration: underline;
  outline: 2px solid var(--brand);
  outline-offset: 1px;
}
section {
  margin-top: 24px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 22px 24px;
}
h2 {
  margin: 0 0 14px;
  font-size: 1.2rem;
  color: var(--heading);
  border-bottom: 1px solid var(--border);
  padding-bottom: 8px;
}
.summary-banner {
  margin: 0 0 10px;
  padding: 14px 16px;
  border-radius: 8px;
  border: 1px solid var(--border);
  border-left: 4px solid var(--brand);
  background: var(--surface-alt);
  font-weight: 600;
  font-size: 1.02rem;
}
.summary-banner.tone-ok { border-left-color: var(--ok-fg); border-color: var(--ok-border); background: var(--ok-bg); color: var(--ok-fg); }
.summary-banner.tone-warn { border-left-color: var(--warn-fg); border-color: var(--warn-border); background: var(--warn-bg); color: var(--warn-fg); }
.summary-banner.tone-err { border-left-color: var(--err-fg); border-color: var(--err-border); background: var(--err-bg); color: var(--err-fg); }
.summary-takeaway {
  margin: 0 0 18px;
  font-size: 0.95rem;
  color: var(--text-muted);
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 12px;
}
.kpi-card {
  background: var(--surface-alt);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 14px 16px;
}
.kpi-label {
  display: block;
  font-size: 0.78rem;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.04em;
  margin-bottom: 4px;
}
.kpi-value {
  display: block;
  font-size: 1.45rem;
  font-weight: 700;
  color: var(--heading);
}
.kpi-card.tone-ok .kpi-value { color: var(--ok-fg); }
.kpi-card.tone-warn .kpi-value { color: var(--warn-fg); }
.kpi-card.tone-err .kpi-value { color: var(--err-fg); }
.findings-list {
  display: grid;
  gap: 14px;
}
.finding-card {
  border: 1px solid var(--border);
  border-left: 4px solid var(--warn-fg);
  border-radius: 8px;
  padding: 16px 18px;
  background: var(--surface-alt);
  break-inside: avoid;
}
.finding-card.tone-err { border-left-color: var(--err-fg); border-color: var(--err-border); }
.finding-card.tone-warn { border-left-color: var(--warn-fg); border-color: var(--warn-border); }
.finding-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.finding-title {
  margin: 0;
  font-size: 1.04rem;
  font-weight: 700;
  color: var(--heading);
}
.meta-pill {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  background: var(--pill-neutral-bg);
  color: var(--pill-neutral-fg);
  border: 1px solid var(--border);
}
.finding-what {
  margin: 0 0 10px;
  font-size: 0.95rem;
}
.transition-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin: 0 0 10px;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--surface);
  border: 1px solid var(--border);
  font-size: 0.88rem;
}
.transition-side {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.transition-label {
  font-size: 0.76rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  font-weight: 600;
}
.transition-arrow {
  color: var(--brand);
  font-weight: 700;
}
.finding-meta {
  display: grid;
  gap: 6px;
  margin: 0;
  font-size: 0.88rem;
}
.finding-meta div {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: baseline;
}
.finding-meta dt {
  font-weight: 600;
  color: var(--text-muted);
}
.finding-meta dd {
  margin: 0;
}
.finding-guidance {
  margin: 10px 0 0;
  padding-top: 10px;
  border-top: 1px dashed var(--border);
  display: grid;
  gap: 6px;
  font-size: 0.88rem;
  color: var(--text-muted);
}
.finding-guidance p {
  margin: 0;
}
.finding-guidance strong {
  color: var(--text);
}
.finding-code {
  margin: 8px 0 0;
  font-size: 0.78rem;
  color: var(--text-muted);
}
.empty-state {
  margin: 0;
  padding: 16px 18px;
  border-radius: 8px;
  border: 1px solid var(--ok-border);
  background: var(--ok-bg);
  color: var(--ok-fg);
  font-weight: 600;
}
.glossary-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 10px;
  margin: 0;
}
.glossary-item {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
}
.glossary-item dt {
  font-weight: 700;
  color: var(--heading);
  font-size: 0.9rem;
  margin-bottom: 3px;
}
.glossary-item dd {
  margin: 0;
  font-size: 0.85rem;
  color: var(--text-muted);
}
details {
  margin-top: 14px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface-alt);
  padding: 10px 14px;
}
details summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--heading);
  list-style: disclosure-closed;
}
details[open] summary {
  list-style: disclosure-open;
  margin-bottom: 12px;
}
.table-wrap {
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
}
table {
  width: 100%;
  border-collapse: collapse;
  background: var(--surface);
  font-size: 0.9rem;
}
th, td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  vertical-align: top;
}
th {
  background: var(--table-head-bg);
  color: var(--heading);
  font-weight: 600;
  white-space: nowrap;
}
tbody tr:nth-child(even) { background: var(--table-zebra); }
tbody tr:last-child td { border-bottom: none; }
code {
  color: var(--code-fg);
  background: var(--code-bg);
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid var(--border);
  font-family: ui-monospace, "Cascadia Mono", Consolas, monospace;
  font-size: 0.85em;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.muted-value {
  color: var(--text-muted);
  font-style: italic;
}
.type-label {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px;
}
.snapshot-list {
  display: grid;
  gap: 4px;
  margin: 0;
  font-size: 0.84rem;
}
.snapshot-list div {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  align-items: baseline;
}
.snapshot-list dt {
  color: var(--text-muted);
  font-weight: 600;
}
.snapshot-list dd {
  margin: 0;
}
.report-footer {
  margin-top: 28px;
  text-align: center;
  font-size: 0.82rem;
  color: var(--text-muted);
}
@media (max-width: 720px) {
  main { padding: 14px 12px 36px; }
  .report-header { padding: 18px 16px; }
  .report-header h1 { font-size: 1.38rem; }
  section { padding: 16px 14px; }
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media print {
  :root {
    --bg: #FFFFFF;
    --surface: #FFFFFF;
    --surface-alt: #F8FAFC;
    --border: #CBD5E1;
    --text: #111827;
    --text-muted: #374151;
    --heading: #0F172A;
    --brand: #1D4ED8;
    --code-bg: #F1F5F9;
    --code-fg: #0F172A;
    --table-head-bg: #F1F5F9;
    --table-zebra: #F8FAFC;
    --pill-neutral-bg: #F1F5F9;
    --pill-neutral-fg: #0F172A;
    --ok-bg: #ECFDF5;
    --ok-fg: #065F46;
    --ok-border: #6EE7B7;
    --warn-bg: #FFFBEB;
    --warn-fg: #92400E;
    --warn-border: #FCD34D;
    --err-bg: #FEF2F2;
    --err-fg: #991B1B;
    --err-border: #FCA5A5;
    --info-bg: #EFF6FF;
    --info-fg: #1E40AF;
    --info-border: #93C5FD;
  }
  body { background: #FFFFFF; color: #111827; }
  main { max-width: none; padding: 0; }
  .report-header { background: #FFFFFF; color: #0F172A; border: 2px solid #0F172A; }
  .report-header h1, .report-subtitle, .brand-tagline, .brand-badge { color: #0F172A; }
  .brand-badge { background: #F1F5F9; border-color: #0F172A; }
  .toc { display: none; }
  details > :not(summary) { display: block; }
  .table-wrap { overflow: visible; }
  table { font-size: 0.8rem; table-layout: auto; }
  th, td { white-space: normal; word-break: break-word; padding: 6px 8px; }
  section, .finding-card, .kpi-card, .glossary-item { break-inside: avoid; }
}"""


def write_html_report(
    report: Any,
    path: str | Path,
    *,
    lang: str = DEFAULT_LANGUAGE,
    theme: str = DEFAULT_THEME,
) -> None:
    """Write one complete report as deterministic, standalone UTF-8 HTML5.

    Parent directories are never created. An existing file is replaced.
    """
    language = normalize_language(lang)
    visual_theme = normalize_theme(theme)
    output = Path(path)
    if output.exists() and output.is_dir():
        raise IsADirectoryError(f"HTML report path is not a file: {output}")
    if not output.parent.is_dir():
        raise FileNotFoundError(
            f"HTML report directory not found: {output.parent}"
        )

    document = _render_document(report, language, visual_theme)
    fd, temp_name = tempfile.mkstemp(
        prefix=".vzor_html_",
        suffix=".tmp",
        dir=output.parent,
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(document)
        os.replace(temp_path, output)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def _render_document(report: Any, lang: str, theme: str) -> str:
    from .comparison import ComparisonReport
    from .inspection import InspectionReport
    from .schema_drift import SchemaDriftReport
    from .validation import ValidationReport

    if isinstance(report, InspectionReport):
        title = tr(lang, "title_inspection")
        subtitle = tr(lang, "subtitle_inspection")
        if report.has_warnings:
            pill_label = tr(lang, "status_warning")
            pill_class = "status-warn"
            pill_icon = "⚠"
        else:
            pill_label = tr(lang, "status_ok_inspection")
            pill_class = "status-ok"
            pill_icon = "✓"
        nav_items = (
            ("executive-summary", tr(lang, "sec_executive_summary")),
            ("quality-warnings", tr(lang, "sec_quality_warnings")),
            ("column-profiles", tr(lang, "sec_column_profiles")),
            ("observed-schema", tr(lang, "sec_observed_schema")),
            ("suggested-schema", tr(lang, "sec_suggested_schema")),
            ("glossary", tr(lang, "sec_glossary")),
        )
        content = _inspection_content(report, lang)
    elif isinstance(report, ValidationReport):
        title = tr(lang, "title_validation")
        subtitle = tr(lang, "subtitle_validation")
        if not report.is_valid:
            pill_label = tr(lang, "status_error")
            pill_class = "status-err"
            pill_icon = "✕"
        elif report.warning_count > 0:
            pill_label = tr(lang, "status_warning")
            pill_class = "status-warn"
            pill_icon = "⚠"
        else:
            pill_label = tr(lang, "status_ok")
            pill_class = "status-ok"
            pill_icon = "✓"
        nav_items = (
            ("executive-summary", tr(lang, "sec_executive_summary")),
            ("validation-findings", tr(lang, "sec_validation_issues")),
            ("validation-table", tr(lang, "sec_technical_table")),
            ("glossary", tr(lang, "sec_glossary")),
        )
        content = _validation_content(report, lang)
    elif isinstance(report, ComparisonReport):
        title = tr(lang, "title_comparison")
        subtitle = tr(lang, "subtitle_comparison")
        if report.has_changes:
            pill_label = tr(lang, "status_changes")
            pill_class = "status-info"
            pill_icon = "ℹ"
        else:
            pill_label = tr(lang, "status_ok_comparison")
            pill_class = "status-ok"
            pill_icon = "✓"
        nav_items = (
            ("executive-summary", tr(lang, "sec_executive_summary")),
            ("column-comparisons", tr(lang, "sec_column_comparisons")),
            ("comparison-summary", tr(lang, "sec_comparison_summary")),
            ("glossary", tr(lang, "sec_glossary")),
        )
        content = _comparison_content(report, lang)
    elif isinstance(report, SchemaDriftReport):
        title = tr(lang, "title_drift")
        subtitle = tr(lang, "subtitle_drift")
        if report.error_count > 0:
            pill_label = tr(lang, "status_error")
            pill_class = "status-err"
            pill_icon = "✕"
        elif report.warning_count > 0:
            pill_label = tr(lang, "status_warning")
            pill_class = "status-warn"
            pill_icon = "⚠"
        else:
            pill_label = tr(lang, "status_ok_drift")
            pill_class = "status-ok"
            pill_icon = "✓"
        nav_items = (
            ("executive-summary", tr(lang, "sec_executive_summary")),
            ("drift-findings", tr(lang, "sec_drift_issues")),
            ("drift-table", tr(lang, "sec_technical_table")),
            ("glossary", tr(lang, "sec_glossary")),
        )
        content = _drift_content(report, lang)
    else:
        raise TypeError(f"Unsupported Vzor report type: {type(report).__name__}")

    theme_vars = _DARK_VARS if theme == "dark" else _LIGHT_VARS
    style_text = f"{theme_vars}\n{_BASE_STYLE}"
    header_html = _render_header(title, subtitle, pill_label, pill_class, pill_icon, lang)
    nav_html = _render_nav(nav_items, lang)
    glossary_html = _render_glossary(lang)
    footer_html = f'<footer class="report-footer">{escape(tr(lang, "footer_text"))}</footer>'

    return "\n".join(
        (
            "<!doctype html>",
            f'<html lang="{escape(lang)}" data-theme="{escape(theme)}">',
            "<head>",
            '  <meta charset="utf-8">',
            '  <meta name="viewport" content="width=device-width, initial-scale=1">',
            f"  <title>{escape(title)}</title>",
            "  <style>",
            _indent_block(style_text.rstrip(), 4),
            "  </style>",
            "</head>",
            "<body>",
            "  <main>",
            _indent_block(header_html, 4),
            _indent_block(nav_html, 4),
            _indent_block(content, 4),
            _indent_block(glossary_html, 4),
            _indent_block(footer_html, 4),
            "  </main>",
            "</body>",
            "</html>",
            "",
        )
    )


def _render_header(
    title: str,
    subtitle: str,
    pill_label: str,
    pill_class: str,
    pill_icon: str,
    lang: str,
) -> str:
    return "\n".join(
        (
            '<header class="report-header">',
            '  <div class="brand-row">',
            '    <div class="brand-mark">',
            '      <span class="brand-badge">VZOR</span>',
            f'      <span class="brand-tagline">{escape(tr(lang, "brand_tagline"))}</span>',
            "    </div>",
            f'    <span class="status-pill {pill_class}"><span aria-hidden="true">{pill_icon}</span> {escape(pill_label)}</span>',
            "  </div>",
            f"  <h1>{escape(title)}</h1>",
            f'  <p class="report-subtitle">{escape(subtitle)}</p>',
            "</header>",
        )
    )


def _render_nav(items: tuple[tuple[str, str], ...], lang: str) -> str:
    links = "".join(
        f'<a href="#{escape(anchor)}">{escape(label)}</a>' for anchor, label in items
    )
    return f'<nav class="toc" aria-label="{escape(tr(lang, "nav_label"))}">{links}</nav>'


def _render_glossary(lang: str) -> str:
    items = []
    for term, definition in glossary_entries(lang):
        items.append(
            "\n".join(
                (
                    '<div class="glossary-item">',
                    f"  <dt>{escape(term)}</dt>",
                    f"  <dd>{escape(definition)}</dd>",
                    "</div>",
                )
            )
        )
    body = '<dl class="glossary-list">\n' + _indent_block("\n".join(items), 2) + "\n</dl>"
    return _section(
        "glossary",
        tr(lang, "sec_glossary"),
        _details(tr(lang, "sec_glossary"), body, open_by_default=False),
    )


def _inspection_content(report: Any, lang: str) -> str:
    tone = "tone-warn" if report.has_warnings else "tone-ok"
    summary_text = format_executive_summary("inspection", report, lang)
    takeaway_text = format_executive_takeaway("inspection", report, lang)
    kpis = _kpi_grid(
        (
            (tr(lang, "kpi_rows"), str(report.row_count), ""),
            (tr(lang, "kpi_columns"), str(report.column_count), ""),
            (tr(lang, "kpi_nullable_columns"), str(report.nullable_columns), ""),
            (
                tr(lang, "kpi_quality_warnings"),
                str(report.warning_count),
                "tone-warn" if report.has_warnings else "tone-ok",
            ),
        )
    )
    exec_body = "\n".join(
        (
            _summary_banner(summary_text, tone),
            f'<p class="summary-takeaway">{escape(takeaway_text)}</p>',
            kpis,
            _details(
                tr(lang, "sec_dataset_summary"),
                _key_value_table(
                    lang,
                    (
                        (field.name, getattr(report.summary, field.name))
                        for field in fields(report.summary)
                    ),
                ),
                open_by_default=False,
            ),
        )
    )

    if report.warnings:
        warning_cards = "\n".join(
            _quality_warning_card(warning, lang) for warning in report.warnings
        )
        warnings_body = f'<div class="findings-list">\n{_indent_block(warning_cards, 2)}\n</div>'
    else:
        warnings_body = f'<p class="empty-state"><span aria-hidden="true">✓</span> {escape(tr(lang, "empty_warnings"))}</p>'

    profile_rows = (
        (
            _code(column.name),
            _logical_type_cell(column.logical_type, lang),
            _code(column.count),
            _code(column.null_count),
            _code(column.unique_count),
            _optional_stats_cell(column.numeric_stats, lang),
        )
        for column in report.profile.columns
    )
    observed_rows = (
        (
            _code(column.name),
            _logical_type_cell(column.logical_type, lang),
            _bool_cell(column.observed_nullable, lang),
            _code(column.observed_unique_count),
            _optional_range_cell(column.observed_range, lang),
            _optional_values_cell(column.observed_values, lang),
        )
        for column in report.observed_schema.columns
    )
    suggested_rows = (
        (
            _code(column.name),
            _logical_type_cell(column.logical_type, lang),
            _bool_cell(column.nullable, lang),
            _optional_range_cell(column.constraints.numeric_range, lang),
            _optional_values_cell(column.constraints.allowed_values, lang),
            _optional_rules_cell(column.constraints, lang),
        )
        for column in report.suggested_schema.columns
    )

    return "\n".join(
        (
            _section("executive-summary", tr(lang, "sec_executive_summary"), exec_body),
            _section("quality-warnings", tr(lang, "sec_quality_warnings"), warnings_body),
            _section(
                "column-profiles",
                tr(lang, "sec_column_profiles"),
                _table(
                    lang,
                    (
                        tr(lang, "col_name"),
                        tr(lang, "col_logical_type"),
                        tr(lang, "col_count"),
                        tr(lang, "col_nulls"),
                        tr(lang, "col_unique"),
                        tr(lang, "col_numeric_stats"),
                    ),
                    profile_rows,
                ),
            ),
            _section(
                "observed-schema",
                tr(lang, "sec_observed_schema"),
                _details(
                    tr(lang, "sec_observed_schema"),
                    _table(
                        lang,
                        (
                            tr(lang, "col_name"),
                            tr(lang, "col_logical_type"),
                            tr(lang, "col_nullable"),
                            tr(lang, "col_unique"),
                            tr(lang, "col_range"),
                            tr(lang, "col_observed_values"),
                        ),
                        observed_rows,
                    ),
                    open_by_default=False,
                ),
            ),
            _section(
                "suggested-schema",
                tr(lang, "sec_suggested_schema"),
                _details(
                    tr(lang, "sec_suggested_schema"),
                    _table(
                        lang,
                        (
                            tr(lang, "col_name"),
                            tr(lang, "col_logical_type"),
                            tr(lang, "col_nullable"),
                            tr(lang, "col_numeric_range"),
                            tr(lang, "col_allowed_values"),
                            tr(lang, "col_explicit_rules"),
                        ),
                        suggested_rows,
                    ),
                    open_by_default=False,
                ),
            ),
        )
    )


def _quality_warning_card(warning: Any, lang: str) -> str:
    title, what_found, why_matters, what_to_check = explain_quality_warning(
        lang, warning.code, warning.column, warning.affected_count
    )
    badge = severity_label(lang, warning.severity, context="inspection")
    meta_rows = [
        f'<div><dt>{escape(tr(lang, "lbl_column"))}:</dt><dd>{_code(warning.column)}</dd></div>'
    ]
    if warning.affected_count is not None:
        affected_text = plural(lang, warning.affected_count, "unit_record", "unit_records")
        meta_rows.append(
            f'<div><dt>{escape(tr(lang, "lbl_affected"))}:</dt><dd>{escape(affected_text)}</dd></div>'
        )
    evidence_lbl = quality_evidence_label(lang, warning.code)
    if warning.examples:
        examples_html = ", ".join(_code(example) for example in warning.examples)
        meta_rows.append(
            f"<div><dt>{escape(evidence_lbl)}:</dt><dd>{examples_html}</dd></div>"
        )
    else:
        meta_rows.append(
            f"<div><dt>{escape(evidence_lbl)}:</dt><dd>{escape(quality_empty_examples_note(lang, warning.code))}</dd></div>"
        )

    return "\n".join(
        (
            '<article class="finding-card tone-warn">',
            '  <div class="finding-top">',
            f'    <span class="status-pill status-warn"><span aria-hidden="true">⚠</span> {escape(badge)}</span>',
            f'    <span class="meta-pill">{escape(warning.column)}</span>',
            f'    <h3 class="finding-title">{escape(title)}</h3>',
            "  </div>",
            f'  <p class="finding-what">{escape(what_found)}</p>',
            '  <dl class="finding-meta">',
            _indent_block("\n".join(meta_rows), 4),
            "  </dl>",
            '  <div class="finding-guidance">',
            f'    <p><strong>{escape(tr(lang, "lbl_why_matters"))}:</strong> {escape(why_matters)}</p>',
            f'    <p><strong>{escape(tr(lang, "lbl_what_to_check"))}:</strong> {escape(what_to_check)}</p>',
            "  </div>",
            f'  <p class="finding-code">{escape(tr(lang, "lbl_technical_code"))}: {_code(warning.code)}</p>',
            "</article>",
        )
    )


def _validation_content(report: Any, lang: str) -> str:
    if not report.is_valid:
        tone = "tone-err"
    elif report.warning_count > 0:
        tone = "tone-warn"
    else:
        tone = "tone-ok"

    summary_text = format_executive_summary("validation", report, lang)
    takeaway_text = format_executive_takeaway("validation", report, lang)
    kpis = _kpi_grid(
        (
            (
                tr(lang, "kpi_validation_status"),
                tr(lang, "val_valid") if report.is_valid else tr(lang, "val_invalid"),
                "tone-ok" if report.is_valid else "tone-err",
            ),
            (
                tr(lang, "kpi_confirmed_errors"),
                str(report.error_count),
                "tone-err" if report.error_count > 0 else "tone-ok",
            ),
            (
                tr(lang, "kpi_warnings"),
                str(report.warning_count),
                "tone-warn" if report.warning_count > 0 else "",
            ),
        )
    )
    exec_body = "\n".join(
        (
            _summary_banner(summary_text, tone),
            f'<p class="summary-takeaway">{escape(takeaway_text)}</p>',
            kpis,
            _details(
                tr(lang, "sec_validation_summary"),
                _key_value_table(
                    lang,
                    (
                        ("is_valid", report.is_valid),
                        ("error_count", report.error_count),
                        ("warning_count", report.warning_count),
                    ),
                ),
                open_by_default=False,
            ),
        )
    )

    if report.issues:
        issue_cards = "\n".join(
            _validation_issue_card(issue, lang) for issue in report.issues
        )
        findings_body = f'<div class="findings-list">\n{_indent_block(issue_cards, 2)}\n</div>'
    else:
        findings_body = f'<p class="empty-state"><span aria-hidden="true">✓</span> {escape(tr(lang, "empty_validation"))}</p>'

    rows = (
        (
            _code(issue.code),
            _code(issue.severity),
            _optional_code_cell(issue.column, lang),
            _optional_code_cell(issue.expected, lang),
            _optional_code_cell(issue.observed, lang),
        )
        for issue in report.issues
    )

    return "\n".join(
        (
            _section("executive-summary", tr(lang, "sec_executive_summary"), exec_body),
            _section(
                "validation-findings",
                tr(lang, "sec_validation_issues"),
                findings_body,
            ),
            _section(
                "validation-table",
                tr(lang, "sec_technical_table"),
                _details(
                    tr(lang, "sec_technical_table"),
                    _table(
                        lang,
                        (
                            tr(lang, "col_code"),
                            tr(lang, "col_severity"),
                            tr(lang, "col_column"),
                            tr(lang, "col_expected"),
                            tr(lang, "col_observed"),
                        ),
                        rows,
                    ),
                    open_by_default=True,
                ),
            ),
        )
    )


def _validation_issue_card(issue: Any, lang: str) -> str:
    is_error = issue.severity == "error"
    tone_class = "tone-err" if is_error else "tone-warn"
    pill_class = "status-err" if is_error else "status-warn"
    pill_icon = "✕" if is_error else "⚠"
    badge = severity_label(lang, issue.severity, context="validation")
    title, what_found, why_matters, what_to_check = explain_validation_issue(
        lang, issue.code, issue.column, issue.expected
    )

    meta_rows = []
    if issue.column is not None:
        meta_rows.append(
            f'<div><dt>{escape(tr(lang, "lbl_column"))}:</dt><dd>{_code(issue.column)}</dd></div>'
        )
    if issue.expected is not None:
        meta_rows.append(
            f'<div><dt>{escape(tr(lang, "lbl_expected"))}:</dt><dd>{_code(issue.expected)}</dd></div>'
        )
    if issue.observed is not None:
        meta_rows.append(
            f'<div><dt>{escape(tr(lang, "lbl_observed"))}:</dt><dd>{_code(issue.observed)}</dd></div>'
        )

    col_pill = (
        f'    <span class="meta-pill">{escape(issue.column)}</span>'
        if issue.column is not None
        else ""
    )
    parts = [
        f'<article class="finding-card {tone_class}">',
        '  <div class="finding-top">',
        f'    <span class="status-pill {pill_class}"><span aria-hidden="true">{pill_icon}</span> {escape(badge)}</span>',
    ]
    if col_pill:
        parts.append(col_pill)
    parts.extend(
        (
            f'    <h3 class="finding-title">{escape(title)}</h3>',
            "  </div>",
            f'  <p class="finding-what">{escape(what_found)}</p>',
        )
    )
    if meta_rows:
        parts.extend(
            (
                '  <dl class="finding-meta">',
                _indent_block("\n".join(meta_rows), 4),
                "  </dl>",
            )
        )
    parts.extend(
        (
            '  <div class="finding-guidance">',
            f'    <p><strong>{escape(tr(lang, "lbl_why_matters"))}:</strong> {escape(why_matters)}</p>',
            f'    <p><strong>{escape(tr(lang, "lbl_what_to_check"))}:</strong> {escape(what_to_check)}</p>',
            "  </div>",
            f'  <p class="finding-code">{escape(tr(lang, "lbl_technical_code"))}: {_code(issue.code)}</p>',
            "</article>",
        )
    )
    return "\n".join(parts)


def _comparison_content(report: Any, lang: str) -> str:
    tone = "tone-warn" if report.has_changes else "tone-ok"
    summary_text = format_executive_summary("comparison", report, lang)
    takeaway_text = format_executive_takeaway("comparison", report, lang)
    kpis = _kpi_grid(
        (
            (tr(lang, "kpi_before_rows"), str(report.before_row_count), ""),
            (tr(lang, "kpi_after_rows"), str(report.after_row_count), ""),
            (
                tr(lang, "kpi_added_columns"),
                str(report.added_columns),
                "tone-ok" if report.added_columns > 0 else "",
            ),
            (
                tr(lang, "kpi_removed_columns"),
                str(report.removed_columns),
                "tone-err" if report.removed_columns > 0 else "",
            ),
            (
                tr(lang, "kpi_changed_columns"),
                str(report.changed_columns),
                "tone-warn" if report.changed_columns > 0 else "",
            ),
            (tr(lang, "kpi_unchanged_columns"), str(report.unchanged_columns), ""),
        )
    )
    exec_body = "\n".join(
        (
            _summary_banner(summary_text, tone),
            f'<p class="summary-takeaway">{escape(takeaway_text)}</p>',
            kpis,
        )
    )

    rows = (
        (
            _code(column.name),
            _comparison_status_badge(column.status, lang),
            _comparison_changes_cell(column.changes, lang),
            _observed_snapshot_html(column.before, lang),
            _observed_snapshot_html(column.after, lang),
        )
        for column in report.columns
    )

    return "\n".join(
        (
            _section("executive-summary", tr(lang, "sec_executive_summary"), exec_body),
            _section(
                "column-comparisons",
                tr(lang, "sec_column_comparisons"),
                _table(
                    lang,
                    (
                        tr(lang, "col_name"),
                        tr(lang, "col_status"),
                        tr(lang, "col_changes"),
                        tr(lang, "col_before"),
                        tr(lang, "col_after"),
                    ),
                    rows,
                ),
            ),
            _section(
                "comparison-summary",
                tr(lang, "sec_comparison_summary"),
                _details(
                    tr(lang, "sec_comparison_summary"),
                    _key_value_table(
                        lang,
                        (
                            ("before_row_count", report.before_row_count),
                            ("after_row_count", report.after_row_count),
                            ("row_count_changed", report.row_count_changed),
                            ("added_columns", report.added_columns),
                            ("removed_columns", report.removed_columns),
                            ("changed_columns", report.changed_columns),
                            ("unchanged_columns", report.unchanged_columns),
                        ),
                    ),
                    open_by_default=False,
                ),
            ),
        )
    )


def _comparison_status_badge(status: str, lang: str) -> str:
    css, icon = {
        "added": ("status-ok", "+"),
        "removed": ("status-err", "−"),
        "changed": ("status-warn", "~"),
        "unchanged": ("status-info", "="),
    }.get(status, ("status-info", "ℹ"))
    label = comparison_status_label(lang, status)
    return f'<span class="status-pill {css}"><span aria-hidden="true">{icon}</span> {escape(label)}</span>'


def _comparison_changes_cell(changes: tuple[str, ...], lang: str) -> str:
    if not changes:
        return _code(changes)
    parts = [
        f"{escape(comparison_change_label(lang, change))} ({_code(change)})"
        for change in changes
    ]
    return "<br>".join(parts)


def _drift_content(report: Any, lang: str) -> str:
    if report.error_count > 0:
        tone = "tone-err"
    elif report.warning_count > 0:
        tone = "tone-warn"
    else:
        tone = "tone-ok"

    summary_text = format_executive_summary("drift", report, lang)
    takeaway_text = format_executive_takeaway("drift", report, lang)
    kpis = _kpi_grid(
        (
            (
                tr(lang, "kpi_drift_status"),
                tr(lang, "val_yes") if report.has_drift else tr(lang, "val_no"),
                tone,
            ),
            (
                tr(lang, "kpi_confirmed_errors"),
                str(report.error_count),
                "tone-err" if report.error_count > 0 else "tone-ok",
            ),
            (
                tr(lang, "kpi_warnings"),
                str(report.warning_count),
                "tone-warn" if report.warning_count > 0 else "",
            ),
        )
    )
    exec_body = "\n".join(
        (
            _summary_banner(summary_text, tone),
            f'<p class="summary-takeaway">{escape(takeaway_text)}</p>',
            kpis,
            _details(
                tr(lang, "sec_drift_summary"),
                _key_value_table(
                    lang,
                    (
                        ("has_drift", report.has_drift),
                        ("error_count", report.error_count),
                        ("warning_count", report.warning_count),
                    ),
                ),
                open_by_default=False,
            ),
        )
    )

    if report.issues:
        cards = "\n".join(_drift_issue_card(issue, lang) for issue in report.issues)
        findings_body = f'<div class="findings-list">\n{_indent_block(cards, 2)}\n</div>'
    else:
        findings_body = f'<p class="empty-state"><span aria-hidden="true">✓</span> {escape(tr(lang, "empty_drift"))}</p>'

    rows = (
        (_code(issue.code), _code(issue.severity), _code(issue.column))
        for issue in report.issues
    )

    return "\n".join(
        (
            _section("executive-summary", tr(lang, "sec_executive_summary"), exec_body),
            _section("drift-findings", tr(lang, "sec_drift_issues"), findings_body),
            _section(
                "drift-table",
                tr(lang, "sec_technical_table"),
                _details(
                    tr(lang, "sec_technical_table"),
                    _table(
                        lang,
                        (
                            tr(lang, "col_code"),
                            tr(lang, "col_severity"),
                            tr(lang, "col_column"),
                        ),
                        rows,
                    ),
                    open_by_default=True,
                ),
            ),
        )
    )


def _drift_issue_card(issue: Any, lang: str) -> str:
    is_error = issue.severity == "error"
    tone_class = "tone-err" if is_error else "tone-warn"
    pill_class = "status-err" if is_error else "status-warn"
    pill_icon = "✕" if is_error else "⚠"
    badge = severity_label(lang, issue.severity, context="drift")
    title, what_found, why_matters, what_to_check = explain_drift_issue(
        lang, issue.code, issue.severity, issue.column
    )
    transition = drift_before_after(lang, issue.code, issue.severity)
    parts = [
        f'<article class="finding-card {tone_class}">',
        '  <div class="finding-top">',
        f'    <span class="status-pill {pill_class}"><span aria-hidden="true">{pill_icon}</span> {escape(badge)}</span>',
        f'    <span class="meta-pill">{escape(issue.column)}</span>',
        f'    <h3 class="finding-title">{escape(title)}</h3>',
        "  </div>",
        f'  <p class="finding-what">{escape(what_found)}</p>',
    ]
    if transition is not None:
        before_label, after_label = transition
        parts.extend(
            (
                '  <div class="transition-strip">',
                f'    <span class="transition-side"><span class="transition-label">{escape(tr(lang, "lbl_before"))}:</span> <span>{escape(before_label)}</span></span>',
                '    <span class="transition-arrow" aria-hidden="true">→</span>',
                f'    <span class="transition-side"><span class="transition-label">{escape(tr(lang, "lbl_after"))}:</span> <span>{escape(after_label)}</span></span>',
                "  </div>",
            )
        )
    parts.extend(
        (
            '  <div class="finding-guidance">',
            f'    <p><strong>{escape(tr(lang, "lbl_why_matters"))}:</strong> {escape(why_matters)}</p>',
            f'    <p><strong>{escape(tr(lang, "lbl_what_to_check"))}:</strong> {escape(what_to_check)}</p>',
            "  </div>",
            f'  <p class="finding-code">{escape(tr(lang, "lbl_technical_code"))}: {_code(issue.code)}</p>',
            "</article>",
        )
    )
    return "\n".join(parts)


def _summary_banner(value: str, tone: str) -> str:
    return f'<p class="summary-banner {tone}">{escape(value)}</p>'


def _kpi_grid(cards: tuple[tuple[str, str, str], ...]) -> str:
    items = []
    for label, value, tone in cards:
        tone_suffix = f" {tone}" if tone else ""
        items.append(
            "\n".join(
                (
                    f'<div class="kpi-card{tone_suffix}">',
                    f'  <span class="kpi-label">{escape(label)}</span>',
                    f'  <span class="kpi-value">{escape(value)}</span>',
                    "</div>",
                )
            )
        )
    return '<div class="kpi-grid">\n' + _indent_block("\n".join(items), 2) + "\n</div>"


def _section(section_id: str, title: str, content: str) -> str:
    return "\n".join(
        (
            f'<section id="{escape(section_id)}">',
            f"  <h2>{escape(title)}</h2>",
            _indent_block(content, 2),
            "</section>",
        )
    )


def _details(summary: str, content: str, *, open_by_default: bool) -> str:
    open_attr = " open" if open_by_default else ""
    return "\n".join(
        (
            f"<details{open_attr}>",
            f"  <summary>{escape(summary)}</summary>",
            _indent_block(content, 2),
            "</details>",
        )
    )


def _key_value_table(lang: str, rows: Iterable[tuple[str, Any]]) -> str:
    return _table(
        lang,
        (tr(lang, "col_metric"), tr(lang, "col_value")),
        (
            (_code(name), _bool_cell(value, lang) if isinstance(value, bool) else _code(value))
            for name, value in rows
        ),
    )


def _table(
    lang: str,
    headers: tuple[str, ...],
    rows: Iterable[tuple[str, ...]],
) -> str:
    materialized = tuple(rows)
    header = "".join(f'<th scope="col">{escape(value)}</th>' for value in headers)
    body = [
        '<div class="table-wrap">',
        "  <table>",
        "    <thead>",
        f"      <tr>{header}</tr>",
        "    </thead>",
        "    <tbody>",
    ]
    if materialized:
        for row in materialized:
            body.append(
                "      <tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
            )
    else:
        body.append(
            f'      <tr><td colspan="{len(headers)}">{escape(tr(lang, "empty_table"))}</td></tr>'
        )
    body.extend(("    </tbody>", "  </table>", "</div>"))
    return "\n".join(body)


def _code(value: Any) -> str:
    return f"<code>{escape(_display(value), quote=True)}</code>"


def _display(value: Any) -> str:
    if value is None:
        return "None"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, tuple):
        return "[" + ", ".join(_display(item) for item in value) + "]"
    return str(value)


def _numeric_stats(value: Any) -> str:
    if value is None:
        return "None"
    return ", ".join(
        f"{field.name}={_display(getattr(value, field.name))}"
        for field in fields(value)
    )


def _numeric_range(value: Any) -> str:
    if value is None:
        return "None"
    return f"min={_display(value.min)}, max={_display(value.max)}"


def _logical_type_cell(logical_type: str, lang: str) -> str:
    friendly = logical_type_label(lang, logical_type)
    return (
        f'<span class="type-label"><span>{escape(friendly)}</span> '
        f"{_code(logical_type)}</span>"
    )


def _bool_cell(value: bool, lang: str) -> str:
    label = tr(lang, "val_yes") if value else tr(lang, "val_no")
    return escape(label)


def _muted(text: str) -> str:
    return f'<span class="muted-value">{escape(text)}</span>'


def _optional_code_cell(value: Any, lang: str) -> str:
    if value is None:
        return _muted(tr(lang, "not_applicable"))
    if isinstance(value, bool):
        return _bool_cell(value, lang)
    return _code(value)


def _optional_stats_cell(value: Any, lang: str) -> str:
    if value is None:
        return _muted(tr(lang, "not_applicable"))
    return _code(_numeric_stats(value))


def _optional_range_cell(value: Any, lang: str) -> str:
    if value is None:
        return _muted(tr(lang, "not_applicable"))
    return _code(_numeric_range(value))


def _optional_values_cell(value: Any, lang: str) -> str:
    if value is None:
        return _muted(tr(lang, "not_applicable"))
    return _code(value)


def _optional_rules_cell(constraints: Any, lang: str) -> str:
    rendered = _explicit_rules(constraints)
    if rendered is None:
        return _muted(tr(lang, "not_applicable"))
    return _code(rendered)


def _explicit_rules(constraints: Any) -> str | None:
    parts = []
    if constraints.pattern is not None:
        parts.append(f"pattern={constraints.pattern}")
    if constraints.date_format is not None:
        parts.append(f"date_format={constraints.date_format}")
    if constraints.format is not None:
        parts.append(f"format={constraints.format}")
    if constraints.min_length is not None:
        parts.append(f"min_length={constraints.min_length}")
    if constraints.max_length is not None:
        parts.append(f"max_length={constraints.max_length}")
    return ", ".join(parts) if parts else None


def _observed_snapshot_html(value: Any, lang: str) -> str:
    if value is None:
        return _muted(tr(lang, "snapshot_absent"))
    type_friendly = logical_type_label(lang, value.logical_type)
    nullable_text = tr(lang, "val_yes") if value.observed_nullable else tr(lang, "val_no")
    rows = [
        (
            tr(lang, "col_logical_type"),
            f"{escape(type_friendly)} ({_code(f'logical_type={value.logical_type}')})",
        ),
        (tr(lang, "col_nullable"), escape(nullable_text)),
        (tr(lang, "col_unique"), _code(value.observed_unique_count)),
    ]
    if value.observed_range is not None:
        rows.append((tr(lang, "col_range"), _code(_numeric_range(value.observed_range))))
    if value.observed_values is not None:
        rows.append((tr(lang, "col_observed_values"), _code(value.observed_values)))
    inner = "\n".join(
        f"  <div><dt>{escape(label)}:</dt><dd>{content}</dd></div>"
        for label, content in rows
    )
    return f'<dl class="snapshot-list">\n{inner}\n</dl>'


def _indent_block(value: str, spaces: int) -> str:
    prefix = " " * spaces
    return "\n".join(prefix + line for line in value.splitlines())
