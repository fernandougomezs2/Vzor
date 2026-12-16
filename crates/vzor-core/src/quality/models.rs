/// Severity assigned to automatic data-quality findings.
///
/// Automatic inspection anomalies are always warnings, never confirmed errors.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum QualitySeverity {
    Warning,
}

/// Stable identifier for conservative data-quality anomalies detected during inspection.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum QualityWarningCode {
    AllNullColumn,
    WhitespacePadding,
    NullLikeString,
    CategoryVariant,
    PossibleTypo,
    MixedDateFormats,
    NumericOutlier,
}

impl QualityWarningCode {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::AllNullColumn => "all_null_column",
            Self::WhitespacePadding => "whitespace_padding",
            Self::NullLikeString => "null_like_string",
            Self::CategoryVariant => "category_variant",
            Self::PossibleTypo => "possible_typo",
            Self::MixedDateFormats => "mixed_date_formats",
            Self::NumericOutlier => "numeric_outlier",
        }
    }
}

/// One conservative, deterministic data-quality warning with bounded evidence.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct QualityWarning {
    pub code: QualityWarningCode,
    pub severity: QualitySeverity,
    pub column: String,
    pub affected_count: Option<usize>,
    pub examples: Vec<String>,
    pub detail: String,
}

impl QualityWarning {
    pub fn new(
        code: QualityWarningCode,
        column: String,
        affected_count: Option<usize>,
        examples: Vec<String>,
        detail: String,
    ) -> Self {
        Self {
            code,
            severity: QualitySeverity::Warning,
            column,
            affected_count,
            examples,
            detail,
        }
    }
}
