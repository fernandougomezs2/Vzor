use std::net::{Ipv4Addr, Ipv6Addr};

use regex::Regex;

use crate::schema::{SuggestedColumnSchema, SuggestedDatasetSchema};

use super::ValidationConfigError;

/// Supported explicit date formats for `InvalidDateFormat` validation.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum DateFormat {
    IsoDate,        // %Y-%m-%d
    DayMonthYearSl, // %d/%m/%Y
    MonthDayYearSl, // %m/%d/%Y
    YearMonthDaySl, // %Y/%m/%d
    DayMonthYearHy, // %d-%m-%Y
    CompactIsoDate, // %Y%m%d
    IsoDateTimeT,   // %Y-%m-%dT%H:%M:%S
    IsoDateTimeSp,  // %Y-%m-%d %H:%M:%S
}

impl DateFormat {
    pub(crate) fn parse(spec: &str) -> Option<Self> {
        match spec {
            "%Y-%m-%d" => Some(Self::IsoDate),
            "%d/%m/%Y" => Some(Self::DayMonthYearSl),
            "%m/%d/%Y" => Some(Self::MonthDayYearSl),
            "%Y/%m/%d" => Some(Self::YearMonthDaySl),
            "%d-%m-%Y" => Some(Self::DayMonthYearHy),
            "%Y%m%d" => Some(Self::CompactIsoDate),
            "%Y-%m-%dT%H:%M:%S" => Some(Self::IsoDateTimeT),
            "%Y-%m-%d %H:%M:%S" => Some(Self::IsoDateTimeSp),
            _ => None,
        }
    }

    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::IsoDate => "%Y-%m-%d",
            Self::DayMonthYearSl => "%d/%m/%Y",
            Self::MonthDayYearSl => "%m/%d/%Y",
            Self::YearMonthDaySl => "%Y/%m/%d",
            Self::DayMonthYearHy => "%d-%m-%Y",
            Self::CompactIsoDate => "%Y%m%d",
            Self::IsoDateTimeT => "%Y-%m-%dT%H:%M:%S",
            Self::IsoDateTimeSp => "%Y-%m-%d %H:%M:%S",
        }
    }

    pub(crate) fn is_valid(self, value: &str) -> bool {
        let bytes = value.as_bytes();
        match self {
            Self::IsoDate => parse_ymd_sep(bytes, b'-'),
            Self::YearMonthDaySl => parse_ymd_sep(bytes, b'/'),
            Self::DayMonthYearSl => parse_dmy_sep(bytes, b'/'),
            Self::DayMonthYearHy => parse_dmy_sep(bytes, b'-'),
            Self::MonthDayYearSl => parse_mdy_sep(bytes, b'/'),
            Self::CompactIsoDate => parse_ymd_compact(bytes),
            Self::IsoDateTimeT => parse_iso_datetime_fixed(bytes, b'T'),
            Self::IsoDateTimeSp => parse_iso_datetime_fixed(bytes, b' '),
        }
    }
}

/// Supported explicit syntactic formats for `InvalidFormat` validation.
///
/// These checks validate syntax only; they never verify reachability, DNS
/// resolution, or real-world existence of an email address, URL, or host.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum NamedFormat {
    Email,
    Uuid,
    IsoDate,
    IsoDateTime,
    Url,
    Ipv4,
    Ipv6,
}

impl NamedFormat {
    pub(crate) fn parse(name: &str) -> Option<Self> {
        match name {
            "email" => Some(Self::Email),
            "uuid" => Some(Self::Uuid),
            "iso_date" => Some(Self::IsoDate),
            "iso_datetime" => Some(Self::IsoDateTime),
            "url" => Some(Self::Url),
            "ipv4" => Some(Self::Ipv4),
            "ipv6" => Some(Self::Ipv6),
            _ => None,
        }
    }

    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::Email => "email",
            Self::Uuid => "uuid",
            Self::IsoDate => "iso_date",
            Self::IsoDateTime => "iso_datetime",
            Self::Url => "url",
            Self::Ipv4 => "ipv4",
            Self::Ipv6 => "ipv6",
        }
    }

    pub(crate) fn is_valid(self, value: &str) -> bool {
        match self {
            Self::Email => is_valid_email(value),
            Self::Uuid => is_valid_uuid(value),
            Self::IsoDate => parse_ymd_sep(value.as_bytes(), b'-'),
            Self::IsoDateTime => is_valid_iso_datetime(value),
            Self::Url => is_valid_url(value),
            Self::Ipv4 => value.parse::<Ipv4Addr>().is_ok(),
            Self::Ipv6 => value.parse::<Ipv6Addr>().is_ok(),
        }
    }
}

/// Validated Unicode scalar-value length bounds (`str::chars().count()`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) struct LengthBounds {
    pub(crate) min_length: Option<usize>,
    pub(crate) max_length: Option<usize>,
}

impl LengthBounds {
    pub(crate) fn is_valid(self, value: &str) -> bool {
        let len = value.chars().count();
        if let Some(min) = self.min_length {
            if len < min {
                return false;
            }
        }
        if let Some(max) = self.max_length {
            if len > max {
                return false;
            }
        }
        true
    }

    pub(crate) fn describe(self) -> String {
        match (self.min_length, self.max_length) {
            (Some(min), Some(max)) => format!("min_length={min}, max_length={max}"),
            (Some(min), None) => format!("min_length={min}"),
            (None, Some(max)) => format!("max_length={max}"),
            (None, None) => String::new(),
        }
    }
}

/// Pre-compiled explicit rules for one schema column.
pub(crate) struct CompiledColumnRules {
    pub(crate) pattern: Option<(String, Regex)>,
    pub(crate) date_format: Option<DateFormat>,
    pub(crate) format: Option<NamedFormat>,
    pub(crate) length: Option<LengthBounds>,
}

/// Validates and compiles explicit rules for every column in the schema before
/// scanning dataset rows.
pub(crate) fn compile_schema_rules(
    schema: &SuggestedDatasetSchema,
) -> Result<Vec<CompiledColumnRules>, ValidationConfigError> {
    schema
        .columns
        .iter()
        .map(compile_column_rules)
        .collect::<Result<Vec<_>, _>>()
}

pub(crate) fn compile_column_rules(
    column: &SuggestedColumnSchema,
) -> Result<CompiledColumnRules, ValidationConfigError> {
    let constraints = &column.constraints;

    let length = match (constraints.min_length, constraints.max_length) {
        (Some(min), Some(max)) if min > max => {
            return Err(ValidationConfigError::InvalidLengthBounds {
                column: column.name.clone(),
                min_length: min,
                max_length: max,
            });
        }
        (None, None) => None,
        (min_length, max_length) => Some(LengthBounds {
            min_length,
            max_length,
        }),
    };

    let pattern = match constraints.pattern.as_deref() {
        Some(raw) => {
            let compiled =
                Regex::new(raw).map_err(|error| ValidationConfigError::InvalidPattern {
                    column: column.name.clone(),
                    pattern: raw.to_string(),
                    message: error.to_string(),
                })?;
            Some((raw.to_string(), compiled))
        }
        None => None,
    };

    let date_format = match constraints.date_format.as_deref() {
        Some(raw) => {
            let parsed = DateFormat::parse(raw).ok_or_else(|| {
                ValidationConfigError::UnsupportedDateFormat {
                    column: column.name.clone(),
                    date_format: raw.to_string(),
                }
            })?;
            Some(parsed)
        }
        None => None,
    };

    let format = match constraints.format.as_deref() {
        Some(raw) => {
            let parsed = NamedFormat::parse(raw).ok_or_else(|| {
                ValidationConfigError::UnsupportedFormat {
                    column: column.name.clone(),
                    format: raw.to_string(),
                }
            })?;
            Some(parsed)
        }
        None => None,
    };

    Ok(CompiledColumnRules {
        pattern,
        date_format,
        format,
        length,
    })
}

fn parse_ascii_digits(bytes: &[u8]) -> Option<u32> {
    if bytes.is_empty() {
        return None;
    }
    let mut acc: u32 = 0;
    for &b in bytes {
        if !b.is_ascii_digit() {
            return None;
        }
        acc = acc * 10 + u32::from(b - b'0');
    }
    Some(acc)
}

fn is_leap_year(year: u32) -> bool {
    (year.is_multiple_of(4) && !year.is_multiple_of(100)) || year.is_multiple_of(400)
}

fn days_in_month(year: u32, month: u32) -> Option<u32> {
    match month {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => Some(31),
        4 | 6 | 9 | 11 => Some(30),
        2 => Some(if is_leap_year(year) { 29 } else { 28 }),
        _ => None,
    }
}

fn is_valid_calendar_date(year: u32, month: u32, day: u32) -> bool {
    if !(1..=9999).contains(&year) {
        return false;
    }
    match days_in_month(year, month) {
        Some(max_day) => (1..=max_day).contains(&day),
        None => false,
    }
}

fn is_valid_time(hour: u32, minute: u32, second: u32) -> bool {
    hour <= 23 && minute <= 59 && second <= 59
}

fn parse_ymd_sep(bytes: &[u8], sep: u8) -> bool {
    if bytes.len() != 10 || bytes[4] != sep || bytes[7] != sep {
        return false;
    }
    let (Some(y), Some(m), Some(d)) = (
        parse_ascii_digits(&bytes[0..4]),
        parse_ascii_digits(&bytes[5..7]),
        parse_ascii_digits(&bytes[8..10]),
    ) else {
        return false;
    };
    is_valid_calendar_date(y, m, d)
}

fn parse_dmy_sep(bytes: &[u8], sep: u8) -> bool {
    if bytes.len() != 10 || bytes[2] != sep || bytes[5] != sep {
        return false;
    }
    let (Some(d), Some(m), Some(y)) = (
        parse_ascii_digits(&bytes[0..2]),
        parse_ascii_digits(&bytes[3..5]),
        parse_ascii_digits(&bytes[6..10]),
    ) else {
        return false;
    };
    is_valid_calendar_date(y, m, d)
}

fn parse_mdy_sep(bytes: &[u8], sep: u8) -> bool {
    if bytes.len() != 10 || bytes[2] != sep || bytes[5] != sep {
        return false;
    }
    let (Some(m), Some(d), Some(y)) = (
        parse_ascii_digits(&bytes[0..2]),
        parse_ascii_digits(&bytes[3..5]),
        parse_ascii_digits(&bytes[6..10]),
    ) else {
        return false;
    };
    is_valid_calendar_date(y, m, d)
}

fn parse_ymd_compact(bytes: &[u8]) -> bool {
    if bytes.len() != 8 {
        return false;
    }
    let (Some(y), Some(m), Some(d)) = (
        parse_ascii_digits(&bytes[0..4]),
        parse_ascii_digits(&bytes[4..6]),
        parse_ascii_digits(&bytes[6..8]),
    ) else {
        return false;
    };
    is_valid_calendar_date(y, m, d)
}

fn parse_hms_bytes(bytes: &[u8]) -> bool {
    if bytes.len() != 8 || bytes[2] != b':' || bytes[5] != b':' {
        return false;
    }
    let (Some(h), Some(m), Some(s)) = (
        parse_ascii_digits(&bytes[0..2]),
        parse_ascii_digits(&bytes[3..5]),
        parse_ascii_digits(&bytes[6..8]),
    ) else {
        return false;
    };
    is_valid_time(h, m, s)
}

fn parse_iso_datetime_fixed(bytes: &[u8], sep: u8) -> bool {
    if bytes.len() != 19 || bytes[10] != sep {
        return false;
    }
    parse_ymd_sep(&bytes[0..10], b'-') && parse_hms_bytes(&bytes[11..19])
}

/// Validates ISO 8601 datetime strings: `YYYY-MM-DDTHH:MM:SS` with optional
/// fractional seconds (`.f+`) and optional timezone (`Z` or `±HH:MM`).
fn is_valid_iso_datetime(value: &str) -> bool {
    let bytes = value.as_bytes();
    if bytes.len() < 19 || bytes[10] != b'T' {
        return false;
    }
    if !parse_ymd_sep(&bytes[0..10], b'-') || !parse_hms_bytes(&bytes[11..19]) {
        return false;
    }
    let mut rest = &bytes[19..];

    if let Some(&b'.') = rest.first() {
        rest = &rest[1..];
        let frac_len = rest.iter().take_while(|b| b.is_ascii_digit()).count();
        if frac_len == 0 {
            return false;
        }
        rest = &rest[frac_len..];
    }

    match rest {
        [] => true,
        [b'Z'] => true,
        [b'+' | b'-', h1, h2, b':', m1, m2] => {
            let (Some(oh), Some(om)) = (
                parse_ascii_digits(&[*h1, *h2]),
                parse_ascii_digits(&[*m1, *m2]),
            ) else {
                return false;
            };
            oh <= 23 && om <= 59
        }
        _ => false,
    }
}

/// Pragmatic syntactic email check (RFC-style ASCII local@domain.tld).
/// Does not verify mailbox or domain existence.
fn is_valid_email(value: &str) -> bool {
    if value.is_empty() || value.len() > 254 || !value.is_ascii() {
        return false;
    }
    let Some((local, domain)) = value.split_once('@') else {
        return false;
    };
    if domain.contains('@') {
        return false;
    }
    if local.is_empty()
        || local.len() > 64
        || local.starts_with('.')
        || local.ends_with('.')
        || local.contains("..")
    {
        return false;
    }
    if !local.bytes().all(|b| {
        b.is_ascii_alphanumeric()
            || matches!(
                b,
                b'!' | b'#'
                    | b'$'
                    | b'%'
                    | b'&'
                    | b'\''
                    | b'*'
                    | b'+'
                    | b'-'
                    | b'/'
                    | b'='
                    | b'?'
                    | b'^'
                    | b'_'
                    | b'`'
                    | b'{'
                    | b'|'
                    | b'}'
                    | b'~'
                    | b'.'
            )
    }) {
        return false;
    }

    if domain.is_empty()
        || domain.len() > 253
        || domain.starts_with('.')
        || domain.ends_with('.')
        || !domain.contains('.')
    {
        return false;
    }
    let labels: Vec<&str> = domain.split('.').collect();
    if labels.len() < 2 {
        return false;
    }
    for label in &labels {
        if label.is_empty()
            || label.len() > 63
            || label.starts_with('-')
            || label.ends_with('-')
            || !label
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b == b'-')
        {
            return false;
        }
    }
    let tld = labels[labels.len() - 1];
    tld.len() >= 2 && tld.bytes().all(|b| b.is_ascii_alphabetic())
}

/// Canonical 36-character UUID syntax (`8-4-4-4-12` hex digits).
fn is_valid_uuid(value: &str) -> bool {
    let bytes = value.as_bytes();
    if bytes.len() != 36 {
        return false;
    }
    for (idx, &b) in bytes.iter().enumerate() {
        if matches!(idx, 8 | 13 | 18 | 23) {
            if b != b'-' {
                return false;
            }
        } else if !b.is_ascii_hexdigit() {
            return false;
        }
    }
    true
}

/// Pragmatic syntactic HTTP/HTTPS URL check. Does not verify reachability.
fn is_valid_url(value: &str) -> bool {
    let rest = if let Some(after) = value.strip_prefix("https://") {
        after
    } else if let Some(after) = value.strip_prefix("http://") {
        after
    } else {
        return false;
    };

    if rest.is_empty()
        || value
            .bytes()
            .any(|b| b.is_ascii_whitespace() || b.is_ascii_control())
    {
        return false;
    }

    let authority = rest.split(['/', '?', '#']).next().unwrap_or("");
    if authority.is_empty() {
        return false;
    }

    // Strip optional port (handling bracketed IPv6 hosts like `[::1]:8080`).
    let host = if let Some(after_open) = authority.strip_prefix('[') {
        let Some((ipv6_host, tail)) = after_open.split_once(']') else {
            return false;
        };
        if ipv6_host.parse::<Ipv6Addr>().is_err() {
            return false;
        }
        if let Some(port) = tail.strip_prefix(':') {
            if port.is_empty() || port.parse::<u16>().is_err() {
                return false;
            }
        } else if !tail.is_empty() {
            return false;
        }
        return true;
    } else if let Some((h, port)) = authority.rsplit_once(':') {
        if port.is_empty() || port.parse::<u16>().is_err() {
            return false;
        }
        h
    } else {
        authority
    };

    if host.is_empty() || host.starts_with('.') || host.ends_with('.') || host.contains("..") {
        return false;
    }

    if host == "localhost" || host.parse::<Ipv4Addr>().is_ok() {
        return true;
    }

    if !host.contains('.') {
        return false;
    }

    host.split('.').all(|label| {
        !label.is_empty()
            && label.len() <= 63
            && !label.starts_with('-')
            && !label.ends_with('-')
            && label
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b == b'-')
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn leap_year_and_impossible_dates_are_handled_accurately() {
        let iso = DateFormat::IsoDate;
        assert!(iso.is_valid("2024-02-29")); // leap year
        assert!(iso.is_valid("2000-02-29")); // divisible by 400 -> leap
        assert!(!iso.is_valid("2025-02-29")); // non-leap year
        assert!(!iso.is_valid("1900-02-29")); // divisible by 100 not 400 -> non-leap
        assert!(!iso.is_valid("2025-02-30")); // impossible date
        assert!(!iso.is_valid("2025-04-31")); // April has 30 days
        assert!(!iso.is_valid("2025-13-01")); // invalid month
        assert!(!iso.is_valid("2025-00-10")); // zero month
        assert!(!iso.is_valid("2025-01-00")); // zero day
        assert!(!iso.is_valid("0000-01-01")); // zero year
        assert!(!iso.is_valid("2025-2-01")); // non-padded month
        assert!(!iso.is_valid(" 2025-01-01")); // leading whitespace

        assert!(DateFormat::DayMonthYearSl.is_valid("29/02/2024"));
        assert!(!DateFormat::DayMonthYearSl.is_valid("29/02/2025"));
        assert!(DateFormat::MonthDayYearSl.is_valid("02/29/2024"));
        assert!(!DateFormat::MonthDayYearSl.is_valid("02/30/2024"));
        assert!(DateFormat::CompactIsoDate.is_valid("20240229"));
        assert!(!DateFormat::CompactIsoDate.is_valid("20250229"));
        assert!(DateFormat::IsoDateTimeT.is_valid("2024-02-29T23:59:59"));
        assert!(!DateFormat::IsoDateTimeT.is_valid("2024-02-29T24:00:00"));
        assert!(DateFormat::IsoDateTimeSp.is_valid("2025-03-15 00:00:00"));
    }

    #[test]
    fn named_formats_validate_syntax_deterministically() {
        assert!(NamedFormat::Email.is_valid("ana.perez+sales@example.com"));
        assert!(!NamedFormat::Email.is_valid("not-an-email"));
        assert!(!NamedFormat::Email.is_valid("a..b@example.com"));
        assert!(!NamedFormat::Email.is_valid("user@localhost"));
        assert!(!NamedFormat::Email.is_valid("user@example.1"));

        assert!(NamedFormat::Uuid.is_valid("550e8400-e29b-41d4-a716-446655440000"));
        assert!(NamedFormat::Uuid.is_valid("550E8400-E29B-41D4-A716-446655440000"));
        assert!(!NamedFormat::Uuid.is_valid("550e8400-e29b-41d4-a716-44665544000z"));
        assert!(!NamedFormat::Uuid.is_valid("550e8400e29b41d4a716446655440000"));

        assert!(NamedFormat::IsoDate.is_valid("2024-02-29"));
        assert!(!NamedFormat::IsoDate.is_valid("2025-02-30"));

        assert!(NamedFormat::IsoDateTime.is_valid("2024-02-29T12:30:45Z"));
        assert!(NamedFormat::IsoDateTime.is_valid("2024-02-29T12:30:45.123456-06:00"));
        assert!(!NamedFormat::IsoDateTime.is_valid("2025-02-30T12:30:45Z"));
        assert!(!NamedFormat::IsoDateTime.is_valid("2024-02-29T12:30:45+25:00"));

        assert!(NamedFormat::Url.is_valid("https://example.com/path?x=1#top"));
        assert!(NamedFormat::Url.is_valid("http://localhost:8080/health"));
        assert!(NamedFormat::Url.is_valid("http://[::1]:8080/health"));
        assert!(!NamedFormat::Url.is_valid("ftp://example.com/file"));
        assert!(!NamedFormat::Url.is_valid("https://example.com/has space"));

        assert!(NamedFormat::Ipv4.is_valid("192.168.1.1"));
        assert!(!NamedFormat::Ipv4.is_valid("256.1.1.1"));
        assert!(!NamedFormat::Ipv4.is_valid("01.2.3.4"));

        assert!(NamedFormat::Ipv6.is_valid("2001:db8::1"));
        assert!(!NamedFormat::Ipv6.is_valid("2001:db8:::1"));
    }

    #[test]
    fn length_bounds_count_unicode_scalar_values_not_bytes() {
        let bounds = LengthBounds {
            min_length: Some(6),
            max_length: Some(6),
        };
        // "México" is 6 Unicode chars, 7 UTF-8 bytes.
        assert_eq!("México".len(), 7);
        assert!(bounds.is_valid("México"));

        let emoji_bounds = LengthBounds {
            min_length: Some(1),
            max_length: Some(2),
        };
        // "🦀" is 1 Unicode char, 4 UTF-8 bytes.
        assert_eq!("🦀".len(), 4);
        assert!(emoji_bounds.is_valid("🦀"));
        assert!(emoji_bounds.is_valid("🦀🎉"));
        assert!(!emoji_bounds.is_valid("🦀🎉🚀"));
    }
}
