use std::collections::{HashMap, HashSet};

use strsim::{damerau_levenshtein, jaro_winkler};

use crate::profiling::{
    ColumnInput, ColumnProfile, DatasetInput, DatasetProfile, LogicalType, ProfileValue,
};

use super::{QualityWarning, QualityWarningCode};

/// Maximum number of concrete example strings stored per warning.
const MAX_EXAMPLES: usize = 5;

/// Maximum distinct non-null values eligible for category variant and typo analysis.
const MAX_CARDINALITY_FOR_TEXT_SIMILARITY: usize = 50;

/// Minimum non-null rows required before attempting typo detection.
const MIN_ROWS_FOR_TYPO: usize = 5;

/// Minimum occurrences of the dominant spelling required to treat a rare neighbor as a typo candidate.
const MIN_MAJOR_COUNT_FOR_TYPO: usize = 3;

/// Maximum occurrences of the rare spelling to treat it as a typo candidate.
const MAX_MINOR_COUNT_FOR_TYPO: usize = 2;

/// Minimum ratio `major_count / minor_count` required for typo candidacy.
const MIN_TYPO_FREQUENCY_RATIO: usize = 3;

/// Minimum finite numeric values required before evaluating extreme numeric outliers.
const MIN_FINITE_FOR_OUTLIER: usize = 10;

/// Conservative Tukey extreme fence multiplier (3.0 * IQR).
const EXTREME_IQR_MULTIPLIER: f64 = 3.0;

/// Conservative closed set of common null-placeholder strings (trimmed, ASCII-lowercased).
const NULL_LIKE_TOKENS: &[&str] = &[
    "null",
    "none",
    "nan",
    "na",
    "n/a",
    "#n/a",
    "nil",
    "nulo",
    "undefined",
];

/// Runs all conservative, deterministic quality detectors over a profiled dataset.
///
/// Reuses the already-computed `DatasetProfile` (counts, unique counts, and
/// numeric quartiles) and never mutates the input dataset.
pub fn detect_quality_warnings(
    profile: &DatasetProfile,
    input: &DatasetInput,
) -> Vec<QualityWarning> {
    let mut warnings = Vec::new();

    for (profile_column, input_column) in profile.columns.iter().zip(&input.columns) {
        detect_column_warnings(profile_column, input_column, &mut warnings);
    }

    warnings
}

fn detect_column_warnings(
    profile_column: &ColumnProfile,
    input_column: &ColumnInput,
    warnings: &mut Vec<QualityWarning>,
) {
    // 1. All-null column (only for non-empty datasets).
    if profile_column.count > 0 && profile_column.null_count == profile_column.count {
        warnings.push(QualityWarning::new(
            QualityWarningCode::AllNullColumn,
            profile_column.name.clone(),
            Some(profile_column.count),
            Vec::new(),
            format!(
                "All {} rows in column '{}' are null.",
                profile_column.count, profile_column.name
            ),
        ));
        return;
    }

    match profile_column.logical_type {
        LogicalType::String | LogicalType::Categorical => {
            detect_whitespace_padding(profile_column, input_column, warnings);
            detect_null_like_strings(profile_column, input_column, warnings);
            detect_category_variants_and_typos(profile_column, input_column, warnings);
            detect_mixed_date_formats(profile_column, input_column, warnings);
        }
        LogicalType::Integer | LogicalType::Float => {
            detect_numeric_outliers(profile_column, input_column, warnings);
        }
        LogicalType::Boolean | LogicalType::Datetime | LogicalType::Unknown => {}
    }
}

fn detect_whitespace_padding(
    profile_column: &ColumnProfile,
    input_column: &ColumnInput,
    warnings: &mut Vec<QualityWarning>,
) {
    let mut affected_count = 0usize;
    let mut examples = Vec::new();
    let mut seen_examples = HashSet::new();

    for value in &input_column.values {
        if let ProfileValue::String(text) = value {
            if !text.is_empty() && text.trim() != text {
                affected_count += 1;
                if examples.len() < MAX_EXAMPLES && seen_examples.insert(text.as_str()) {
                    examples.push(text.clone());
                }
            }
        }
    }

    if affected_count > 0 {
        warnings.push(QualityWarning::new(
            QualityWarningCode::WhitespacePadding,
            profile_column.name.clone(),
            Some(affected_count),
            examples,
            format!("{affected_count} value(s) contain leading or trailing whitespace."),
        ));
    }
}

fn detect_null_like_strings(
    profile_column: &ColumnProfile,
    input_column: &ColumnInput,
    warnings: &mut Vec<QualityWarning>,
) {
    let mut affected_count = 0usize;
    let mut examples = Vec::new();
    let mut seen_examples = HashSet::new();

    for value in &input_column.values {
        if let ProfileValue::String(text) = value {
            let trimmed = text.trim();
            if !trimmed.is_empty() && trimmed.len() <= 16 && is_null_like_token(trimmed) {
                affected_count += 1;
                if examples.len() < MAX_EXAMPLES && seen_examples.insert(text.as_str()) {
                    examples.push(text.clone());
                }
            }
        }
    }

    if affected_count > 0 {
        warnings.push(QualityWarning::new(
            QualityWarningCode::NullLikeString,
            profile_column.name.clone(),
            Some(affected_count),
            examples,
            format!(
                "{affected_count} string value(s) resemble null placeholders; values remain non-null strings."
            ),
        ));
    }
}

fn is_null_like_token(trimmed: &str) -> bool {
    if !trimmed.is_ascii() {
        return false;
    }
    let lowered = trimmed.to_ascii_lowercase();
    NULL_LIKE_TOKENS.contains(&lowered.as_str())
}

fn detect_category_variants_and_typos(
    profile_column: &ColumnProfile,
    input_column: &ColumnInput,
    warnings: &mut Vec<QualityWarning>,
) {
    if profile_column.unique_count < 2
        || profile_column.unique_count > MAX_CARDINALITY_FOR_TEXT_SIMILARITY
    {
        return;
    }

    // Collect distinct non-null string values in first-appearance order with exact frequencies.
    let mut distinct_order: Vec<String> = Vec::with_capacity(profile_column.unique_count);
    let mut counts: HashMap<String, usize> = HashMap::with_capacity(profile_column.unique_count);
    let mut non_null_rows = 0usize;

    for value in &input_column.values {
        if let ProfileValue::String(text) = value {
            non_null_rows += 1;
            if let Some(entry) = counts.get_mut(text) {
                *entry += 1;
            } else {
                distinct_order.push(text.clone());
                counts.insert(text.clone(), 1);
            }
        }
    }

    if distinct_order.len() < 2 {
        return;
    }

    // Group distinct spellings by canonical key (trimmed, single-spaced, lowercased, Latin diacritics folded).
    let mut group_order: Vec<String> = Vec::new();
    let mut groups: HashMap<String, Vec<(String, usize)>> = HashMap::new();

    for value in &distinct_order {
        let key = canonical_category_key(value);
        if key.is_empty() || !key.chars().any(|c| c.is_alphabetic()) {
            continue;
        }
        let count = counts[value];
        if let Some(members) = groups.get_mut(&key) {
            members.push((value.clone(), count));
        } else {
            group_order.push(key.clone());
            groups.insert(key, vec![(value.clone(), count)]);
        }
    }

    // 3. Category variants: canonical groups with >= 2 distinct original spellings.
    let mut variant_minor_rows = 0usize;
    let mut variant_groups = 0usize;
    let mut variant_examples = Vec::new();

    for key in &group_order {
        let members = &groups[key];
        if members.len() >= 2 {
            variant_groups += 1;
            let max_count = members.iter().map(|(_, c)| *c).max().unwrap_or(0);
            let total_group_rows: usize = members.iter().map(|(_, c)| *c).sum();
            variant_minor_rows += total_group_rows.saturating_sub(max_count);

            if variant_examples.len() < MAX_EXAMPLES {
                let joined = members
                    .iter()
                    .take(3)
                    .map(|(v, _)| v.as_str())
                    .collect::<Vec<_>>()
                    .join(" / ");
                variant_examples.push(joined);
            }
        }
    }

    if variant_groups > 0 {
        warnings.push(QualityWarning::new(
            QualityWarningCode::CategoryVariant,
            profile_column.name.clone(),
            Some(variant_minor_rows),
            variant_examples,
            format!(
                "{variant_groups} category group(s) appear with multiple spellings ({variant_minor_rows} non-dominant row(s))."
            ),
        ));
    }

    // 4. Possible typos: conservative edit-distance comparison over distinct canonical words.
    if non_null_rows < MIN_ROWS_FOR_TYPO {
        return;
    }

    // Collapse each canonical group into its most frequent representative spelling and total frequency.
    let mut candidates: Vec<(String, String, usize)> = Vec::new();
    for key in &group_order {
        let members = &groups[key];
        let total_count: usize = members.iter().map(|(_, c)| *c).sum();
        let representative = members
            .iter()
            .max_by(|a, b| a.1.cmp(&b.1))
            .map(|(v, _)| v.clone())
            .unwrap_or_default();
        if is_typo_eligible_word(&representative, key) {
            candidates.push((key.clone(), representative, total_count));
        }
    }

    if candidates.len() < 2 {
        return;
    }

    let mut flagged_minor_keys = HashSet::new();
    let mut typo_affected_rows = 0usize;
    let mut typo_examples = Vec::new();

    for i in 0..candidates.len() {
        for j in (i + 1)..candidates.len() {
            let (key_a, rep_a, count_a) = &candidates[i];
            let (key_b, rep_b, count_b) = &candidates[j];

            let (major_key, major_rep, major_count, minor_key, minor_rep, minor_count) =
                if count_a >= count_b {
                    (key_a, rep_a, *count_a, key_b, rep_b, *count_b)
                } else {
                    (key_b, rep_b, *count_b, key_a, rep_a, *count_a)
                };

            if major_count < MIN_MAJOR_COUNT_FOR_TYPO
                || minor_count > MAX_MINOR_COUNT_FOR_TYPO
                || major_count < minor_count * MIN_TYPO_FREQUENCY_RATIO
            {
                continue;
            }

            if is_conservative_typo_pair(major_key, minor_key)
                && flagged_minor_keys.insert(minor_key.as_str())
            {
                typo_affected_rows += minor_count;
                if typo_examples.len() < MAX_EXAMPLES {
                    typo_examples.push(format!("{minor_rep} (~{major_rep})"));
                }
            }
        }
    }

    if typo_affected_rows > 0 {
        warnings.push(QualityWarning::new(
            QualityWarningCode::PossibleTypo,
            profile_column.name.clone(),
            Some(typo_affected_rows),
            typo_examples,
            format!(
                "{typo_affected_rows} rare value(s) closely resemble a more frequent spelling in this column."
            ),
        ));
    }
}

fn canonical_category_key(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    let mut prev_space = false;

    for ch in value.trim().chars() {
        if ch.is_whitespace() {
            if !prev_space {
                out.push(' ');
                prev_space = true;
            }
            continue;
        }
        prev_space = false;
        for lower in ch.to_lowercase() {
            out.push(fold_common_latin_diacritic(lower));
        }
    }
    out
}

fn fold_common_latin_diacritic(ch: char) -> char {
    match ch {
        'á' | 'à' | 'ä' | 'â' | 'ã' | 'å' => 'a',
        'é' | 'è' | 'ë' | 'ê' => 'e',
        'í' | 'ì' | 'ï' | 'î' => 'i',
        'ó' | 'ò' | 'ö' | 'ô' | 'õ' => 'o',
        'ú' | 'ù' | 'ü' | 'û' => 'u',
        'ñ' => 'n',
        'ç' => 'c',
        _ => ch,
    }
}

fn is_typo_eligible_word(original: &str, canonical_key: &str) -> bool {
    let trimmed = original.trim();
    let char_len = canonical_key.chars().count();
    if char_len < 4 {
        return false;
    }
    // Never compare identifiers, codes, or strings containing digits.
    if trimmed.chars().any(|c| c.is_ascii_digit()) {
        return false;
    }
    // Skip short all-uppercase codes (e.g. "MXN", "ABCD", "USDE").
    if char_len <= 5
        && trimmed
            .chars()
            .all(|c| !c.is_alphabetic() || c.is_uppercase())
    {
        return false;
    }
    // Only compare word-like strings (letters, spaces, hyphens).
    canonical_key
        .chars()
        .all(|c| c.is_alphabetic() || c == ' ' || c == '-')
}

fn is_conservative_typo_pair(major_key: &str, minor_key: &str) -> bool {
    let len_major = major_key.chars().count();
    let len_minor = minor_key.chars().count();
    let min_len = len_major.min(len_minor);
    let len_diff = len_major.abs_diff(len_minor);

    if len_diff > 2 {
        return false;
    }

    let distance = damerau_levenshtein(major_key, minor_key);
    if distance == 0 {
        return false;
    }

    if min_len <= 6 {
        distance == 1 && jaro_winkler(major_key, minor_key) >= 0.85
    } else {
        distance <= 2 && jaro_winkler(major_key, minor_key) >= 0.88
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
enum ObservedDateKind {
    IsoDash,        // YYYY-MM-DD
    IsoSlash,       // YYYY/MM/DD
    DmySlash,       // DD/MM/YYYY (unambiguous day > 12)
    MdySlash,       // MM/DD/YYYY (unambiguous day > 12)
    AmbiguousSlash, // XX/XX/YYYY (both <= 12)
    DmyDash,        // DD-MM-YYYY
    IsoDateTime,    // YYYY-MM-DD[T ]HH:MM:SS
}

fn detect_mixed_date_formats(
    profile_column: &ColumnProfile,
    input_column: &ColumnInput,
    warnings: &mut Vec<QualityWarning>,
) {
    let mut kind_counts: HashMap<ObservedDateKind, usize> = HashMap::new();
    let mut kind_examples: HashMap<ObservedDateKind, String> = HashMap::new();
    let mut kind_order: Vec<ObservedDateKind> = Vec::new();
    let mut impossible_count = 0usize;
    let mut impossible_examples: Vec<String> = Vec::new();
    let mut seen_impossible: HashSet<&str> = HashSet::new();
    let mut total_non_null = 0usize;
    let mut total_valid_dates = 0usize;

    for value in &input_column.values {
        if let ProfileValue::String(text) = value {
            total_non_null += 1;
            match classify_date_like_string(text) {
                DateClassification::Valid(kind) => {
                    total_valid_dates += 1;
                    if let Some(c) = kind_counts.get_mut(&kind) {
                        *c += 1;
                    } else {
                        kind_order.push(kind);
                        kind_counts.insert(kind, 1);
                        kind_examples.insert(kind, text.clone());
                    }
                }
                DateClassification::Impossible => {
                    impossible_count += 1;
                    if impossible_examples.len() < MAX_EXAMPLES
                        && seen_impossible.insert(text.as_str())
                    {
                        impossible_examples.push(text.clone());
                    }
                }
                DateClassification::NotDate => {}
            }
        }
    }

    let date_like_total = total_valid_dates + impossible_count;
    // Require concrete date evidence (at least 2 date-like values and >= 50% of non-null rows).
    if date_like_total < 2 || date_like_total * 2 < total_non_null {
        return;
    }

    // Count mutually incompatible format families (ambiguous slash dates are compatible with DMY or MDY).
    let has_dmy_slash = kind_counts.contains_key(&ObservedDateKind::DmySlash);
    let has_mdy_slash = kind_counts.contains_key(&ObservedDateKind::MdySlash);
    let has_ambiguous_slash = kind_counts.contains_key(&ObservedDateKind::AmbiguousSlash);

    let mut distinct_families: Vec<(ObservedDateKind, usize)> = Vec::new();
    for &kind in &kind_order {
        if kind == ObservedDateKind::AmbiguousSlash && (has_dmy_slash || has_mdy_slash) {
            continue;
        }
        let mut count = kind_counts[&kind];
        if has_ambiguous_slash
            && ((kind == ObservedDateKind::DmySlash && !has_mdy_slash)
                || (kind == ObservedDateKind::MdySlash && !has_dmy_slash))
        {
            count += kind_counts[&ObservedDateKind::AmbiguousSlash];
        }
        distinct_families.push((kind, count));
    }

    let has_mixed_formats = distinct_families.len() >= 2;
    let has_impossible_dates = impossible_count > 0 && total_valid_dates > 0;

    if !has_mixed_formats && !has_impossible_dates {
        return;
    }

    let mut examples = Vec::new();
    for ex in impossible_examples {
        if examples.len() < MAX_EXAMPLES {
            examples.push(ex);
        }
    }
    for (kind, _) in &distinct_families {
        if examples.len() < MAX_EXAMPLES {
            if let Some(ex) = kind_examples.get(kind) {
                examples.push(ex.clone());
            }
        }
    }

    let dominant_valid = distinct_families.iter().map(|(_, c)| *c).max().unwrap_or(0);
    let non_dominant_valid = total_valid_dates.saturating_sub(dominant_valid);
    let affected_count = impossible_count + non_dominant_valid;

    let detail = match (has_mixed_formats, has_impossible_dates) {
        (true, true) => format!(
            "Observed {} distinct date formats and {impossible_count} impossible calendar date value(s).",
            distinct_families.len()
        ),
        (true, false) => format!(
            "Observed {} distinct date formats ({non_dominant_valid} non-dominant row(s)).",
            distinct_families.len()
        ),
        (false, true) => format!(
            "Observed {impossible_count} date-like value(s) with impossible calendar dates."
        ),
        (false, false) => unreachable!(),
    };

    warnings.push(QualityWarning::new(
        QualityWarningCode::MixedDateFormats,
        profile_column.name.clone(),
        Some(affected_count),
        examples,
        detail,
    ));
}

enum DateClassification {
    Valid(ObservedDateKind),
    Impossible,
    NotDate,
}

fn classify_date_like_string(value: &str) -> DateClassification {
    let bytes = value.as_bytes();
    if bytes.len() == 10 {
        if bytes[4] == b'-' && bytes[7] == b'-' {
            if let Some((y, m, d)) = parse_triple_digits(&bytes[0..4], &bytes[5..7], &bytes[8..10])
            {
                return if is_valid_calendar_date(y, m, d) {
                    DateClassification::Valid(ObservedDateKind::IsoDash)
                } else {
                    DateClassification::Impossible
                };
            }
        } else if bytes[4] == b'/' && bytes[7] == b'/' {
            if let Some((y, m, d)) = parse_triple_digits(&bytes[0..4], &bytes[5..7], &bytes[8..10])
            {
                return if is_valid_calendar_date(y, m, d) {
                    DateClassification::Valid(ObservedDateKind::IsoSlash)
                } else {
                    DateClassification::Impossible
                };
            }
        } else if bytes[2] == b'/' && bytes[5] == b'/' {
            if let Some((a, b, y)) = parse_triple_digits(&bytes[0..2], &bytes[3..5], &bytes[6..10])
            {
                let valid_dmy = is_valid_calendar_date(y, b, a);
                let valid_mdy = is_valid_calendar_date(y, a, b);
                return match (valid_dmy, valid_mdy) {
                    (true, true) => DateClassification::Valid(ObservedDateKind::AmbiguousSlash),
                    (true, false) => DateClassification::Valid(ObservedDateKind::DmySlash),
                    (false, true) => DateClassification::Valid(ObservedDateKind::MdySlash),
                    (false, false) => DateClassification::Impossible,
                };
            }
        } else if bytes[2] == b'-' && bytes[5] == b'-' {
            if let Some((d, m, y)) = parse_triple_digits(&bytes[0..2], &bytes[3..5], &bytes[6..10])
            {
                return if is_valid_calendar_date(y, m, d) {
                    DateClassification::Valid(ObservedDateKind::DmyDash)
                } else {
                    DateClassification::Impossible
                };
            }
        }
    } else if bytes.len() == 19
        && (bytes[10] == b'T' || bytes[10] == b' ')
        && bytes[4] == b'-'
        && bytes[7] == b'-'
        && bytes[13] == b':'
        && bytes[16] == b':'
    {
        if let (Some((y, m, d)), Some((hh, mm, ss))) = (
            parse_triple_digits(&bytes[0..4], &bytes[5..7], &bytes[8..10]),
            parse_triple_digits(&bytes[11..13], &bytes[14..16], &bytes[17..19]),
        ) {
            return if is_valid_calendar_date(y, m, d) && hh <= 23 && mm <= 59 && ss <= 59 {
                DateClassification::Valid(ObservedDateKind::IsoDateTime)
            } else {
                DateClassification::Impossible
            };
        }
    }

    DateClassification::NotDate
}

fn parse_triple_digits(a: &[u8], b: &[u8], c: &[u8]) -> Option<(u32, u32, u32)> {
    Some((
        parse_ascii_u32(a)?,
        parse_ascii_u32(b)?,
        parse_ascii_u32(c)?,
    ))
}

fn parse_ascii_u32(bytes: &[u8]) -> Option<u32> {
    if bytes.is_empty() {
        return None;
    }
    let mut acc = 0u32;
    for &b in bytes {
        if !b.is_ascii_digit() {
            return None;
        }
        acc = acc * 10 + u32::from(b - b'0');
    }
    Some(acc)
}

fn is_valid_calendar_date(year: u32, month: u32, day: u32) -> bool {
    if !(1..=9999).contains(&year) {
        return false;
    }
    let max_day = match month {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 => {
            if (year.is_multiple_of(4) && !year.is_multiple_of(100)) || year.is_multiple_of(400) {
                29
            } else {
                28
            }
        }
        _ => return false,
    };
    (1..=max_day).contains(&day)
}

fn detect_numeric_outliers(
    profile_column: &ColumnProfile,
    input_column: &ColumnInput,
    warnings: &mut Vec<QualityWarning>,
) {
    let Some(stats) = profile_column.numeric_stats.as_ref() else {
        return;
    };

    let iqr = stats.p75 - stats.p25;
    if !iqr.is_finite() || iqr <= 0.0 {
        return;
    }

    let lower_fence = stats.p25 - EXTREME_IQR_MULTIPLIER * iqr;
    let upper_fence = stats.p75 + EXTREME_IQR_MULTIPLIER * iqr;

    let mut finite_count = 0usize;
    let mut outlier_count = 0usize;
    let mut examples = Vec::new();
    let mut seen_examples = HashSet::new();

    for value in &input_column.values {
        let numeric = match value {
            ProfileValue::Integer(v) => Some(*v as f64),
            ProfileValue::Float(v) if v.is_finite() => Some(*v),
            _ => None,
        };
        let Some(v) = numeric else {
            continue;
        };
        finite_count += 1;

        if v < lower_fence || v > upper_fence {
            outlier_count += 1;
            if examples.len() < MAX_EXAMPLES {
                let rendered = format_numeric_example(value);
                if seen_examples.insert(rendered.clone()) {
                    examples.push(rendered);
                }
            }
        }
    }

    // Conservative guardrails: require sufficient sample size and at most 10% extreme points.
    if finite_count < MIN_FINITE_FOR_OUTLIER
        || outlier_count == 0
        || outlier_count * 10 > finite_count
    {
        return;
    }

    warnings.push(QualityWarning::new(
        QualityWarningCode::NumericOutlier,
        profile_column.name.clone(),
        Some(outlier_count),
        examples,
        format!(
            "{outlier_count} finite value(s) lie outside the conservative 3.0*IQR bounds [{lower_fence:.4}, {upper_fence:.4}]."
        ),
    ));
}

fn format_numeric_example(value: &ProfileValue) -> String {
    match value {
        ProfileValue::Integer(v) => v.to_string(),
        ProfileValue::Float(v) => format!("{v}"),
        _ => String::new(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::profiling::profile_structure;

    fn run_detectors(columns: Vec<ColumnInput>) -> Vec<QualityWarning> {
        let input = DatasetInput::new(columns);
        let profile = profile_structure(&input).expect("valid input profiles");
        detect_quality_warnings(&profile, &input)
    }

    #[test]
    fn detects_all_null_column_only_when_non_empty() {
        let empty = run_detectors(vec![ColumnInput::new(
            "empty".to_string(),
            LogicalType::String,
            vec![],
        )]);
        assert!(empty.is_empty());

        let all_null = run_detectors(vec![ColumnInput::new(
            "notes".to_string(),
            LogicalType::Unknown,
            vec![ProfileValue::Null, ProfileValue::Null, ProfileValue::Null],
        )]);
        assert_eq!(all_null.len(), 1);
        assert_eq!(all_null[0].code, QualityWarningCode::AllNullColumn);
        assert_eq!(all_null[0].affected_count, Some(3));
    }

    #[test]
    fn detects_whitespace_padding_and_null_like_strings_without_changing_semantics() {
        let warnings = run_detectors(vec![ColumnInput::new(
            "city".to_string(),
            LogicalType::String,
            vec![
                ProfileValue::String(" Monterrey".to_string()),
                ProfileValue::String("NULL".to_string()),
                ProfileValue::String("N/A".to_string()),
                ProfileValue::String("CDMX ".to_string()),
                ProfileValue::String(String::new()),
                ProfileValue::Null,
            ],
        )]);

        let codes: Vec<_> = warnings.iter().map(|w| w.code).collect();
        assert_eq!(
            codes,
            vec![
                QualityWarningCode::WhitespacePadding,
                QualityWarningCode::NullLikeString,
            ]
        );
        assert_eq!(warnings[0].affected_count, Some(2));
        assert_eq!(warnings[0].examples, vec![" Monterrey", "CDMX "]);
        assert_eq!(warnings[1].affected_count, Some(2));
        assert_eq!(warnings[1].examples, vec!["NULL", "N/A"]);
    }

    #[test]
    fn detects_category_variants_including_case_and_spanish_accents() {
        let warnings = run_detectors(vec![ColumnInput::new(
            "country".to_string(),
            LogicalType::Categorical,
            vec![
                ProfileValue::String("México".to_string()),
                ProfileValue::String("México".to_string()),
                ProfileValue::String("Mexico".to_string()),
                ProfileValue::String("MÉXICO".to_string()),
                ProfileValue::String("España".to_string()),
            ],
        )]);

        assert_eq!(warnings.len(), 1);
        assert_eq!(warnings[0].code, QualityWarningCode::CategoryVariant);
        assert_eq!(warnings[0].affected_count, Some(2));
    }

    #[test]
    fn detects_possible_typo_and_avoids_identifiers_and_balanced_words() {
        // Real typo candidate: "Norte" appears 5 times, "Nrote" appears 1 time.
        let typo_warnings = run_detectors(vec![ColumnInput::new(
            "region".to_string(),
            LogicalType::String,
            vec![
                ProfileValue::String("Norte".to_string()),
                ProfileValue::String("Norte".to_string()),
                ProfileValue::String("Norte".to_string()),
                ProfileValue::String("Norte".to_string()),
                ProfileValue::String("Norte".to_string()),
                ProfileValue::String("Nrote".to_string()),
            ],
        )]);
        assert_eq!(typo_warnings.len(), 1);
        assert_eq!(typo_warnings[0].code, QualityWarningCode::PossibleTypo);
        assert_eq!(typo_warnings[0].affected_count, Some(1));

        // Identifiers with digits must NOT trigger possible_typo.
        let id_warnings = run_detectors(vec![ColumnInput::new(
            "sku".to_string(),
            LogicalType::String,
            vec![
                ProfileValue::String("SKU-1001".to_string()),
                ProfileValue::String("SKU-1001".to_string()),
                ProfileValue::String("SKU-1001".to_string()),
                ProfileValue::String("SKU-1001".to_string()),
                ProfileValue::String("SKU-1002".to_string()),
            ],
        )]);
        assert!(id_warnings.is_empty());

        // Balanced distinct words must NOT trigger possible_typo.
        let balanced_warnings = run_detectors(vec![ColumnInput::new(
            "dir".to_string(),
            LogicalType::String,
            vec![
                ProfileValue::String("east".to_string()),
                ProfileValue::String("east".to_string()),
                ProfileValue::String("east".to_string()),
                ProfileValue::String("west".to_string()),
                ProfileValue::String("west".to_string()),
                ProfileValue::String("west".to_string()),
            ],
        )]);
        assert!(balanced_warnings.is_empty());
    }

    #[test]
    fn detects_mixed_date_formats_and_impossible_dates_without_ambiguous_false_positives() {
        // Consistent ambiguous slash dates should NOT trigger a warning.
        let consistent = run_detectors(vec![ColumnInput::new(
            "d".to_string(),
            LogicalType::String,
            vec![
                ProfileValue::String("05/06/2025".to_string()),
                ProfileValue::String("15/06/2025".to_string()),
                ProfileValue::String("20/06/2025".to_string()),
            ],
        )]);
        assert!(consistent.is_empty());

        // Mixed ISO and DMY + impossible date should trigger warning.
        let mixed = run_detectors(vec![ColumnInput::new(
            "d".to_string(),
            LogicalType::String,
            vec![
                ProfileValue::String("2025-01-15".to_string()),
                ProfileValue::String("2025-01-16".to_string()),
                ProfileValue::String("17/01/2025".to_string()),
                ProfileValue::String("2025-02-30".to_string()),
            ],
        )]);
        assert_eq!(mixed.len(), 1);
        assert_eq!(mixed[0].code, QualityWarningCode::MixedDateFormats);
        assert_eq!(mixed[0].affected_count, Some(2));
    }

    #[test]
    fn detects_conservative_numeric_outliers_and_skips_small_or_zero_iqr_columns() {
        // Small column (< 10 finite values) -> no warning.
        let small = run_detectors(vec![ColumnInput::new(
            "x".to_string(),
            LogicalType::Float,
            vec![
                ProfileValue::Float(10.0),
                ProfileValue::Float(11.0),
                ProfileValue::Float(12.0),
                ProfileValue::Float(10000.0),
            ],
        )]);
        assert!(small.is_empty());

        // Zero IQR (binary/sparse indicator) -> no warning.
        let binary = run_detectors(vec![ColumnInput::new(
            "flag".to_string(),
            LogicalType::Integer,
            vec![ProfileValue::Integer(0); 19]
                .into_iter()
                .chain(std::iter::once(ProfileValue::Integer(1)))
                .collect(),
        )]);
        assert!(binary.is_empty());

        // Clear extreme outlier on 20 rows -> warning.
        let mut values: Vec<ProfileValue> = (1..=19).map(ProfileValue::Integer).collect();
        values.push(ProfileValue::Integer(10_000));
        let outlier = run_detectors(vec![ColumnInput::new(
            "amount".to_string(),
            LogicalType::Integer,
            values,
        )]);
        assert_eq!(outlier.len(), 1);
        assert_eq!(outlier[0].code, QualityWarningCode::NumericOutlier);
        assert_eq!(outlier[0].affected_count, Some(1));
        assert_eq!(outlier[0].examples, vec!["10000"]);
    }
}
