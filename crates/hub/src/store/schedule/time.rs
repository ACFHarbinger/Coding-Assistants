//! UTC instant helpers for Scheduled Goals (#351).
//!
//! Stored timestamps are canonical RFC3339 UTC with millisecond precision
//! and a `Z` suffix so lexical order matches chronological order. Tick
//! `now` values are parsed as real instants, never compared as raw text.

use super::super::HubError;
use chrono::{DateTime, SecondsFormat, Utc};

pub fn parse_utc(label: &str, value: &str) -> Result<DateTime<Utc>, HubError> {
    DateTime::parse_from_rfc3339(value)
        .map(|dt| dt.with_timezone(&Utc))
        .map_err(|_| HubError::Invalid(format!("{label} must be an RFC3339 timestamp")))
}

pub fn to_rfc3339(dt: DateTime<Utc>) -> String {
    dt.to_rfc3339_opts(SecondsFormat::Millis, true)
}

pub fn now_utc_rfc3339() -> String {
    to_rfc3339(Utc::now())
}

pub fn normalize_rfc3339(label: &str, value: &str) -> Result<String, HubError> {
    Ok(to_rfc3339(parse_utc(label, value)?))
}

pub fn seconds_between(earlier: &str, later: &str) -> Result<i64, HubError> {
    Ok((parse_utc("later", later)? - parse_utc("earlier", earlier)?).num_seconds())
}

pub fn add_seconds(ts: &str, secs: i64) -> Result<String, HubError> {
    Ok(to_rfc3339(
        parse_utc("timestamp", ts)? + chrono::Duration::seconds(secs),
    ))
}

pub fn instant_le(left: &str, right: &str) -> Result<bool, HubError> {
    Ok(parse_utc("left", left)? <= parse_utc("right", right)?)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn normalizes_offsets_to_utc_millis_so_lexical_order_matches_time() {
        let stamp = normalize_rfc3339("fire_at", "2026-01-02T03:04:05.678+01:00").unwrap();
        assert_eq!(stamp, "2026-01-02T02:04:05.678Z");
        let earlier = normalize_rfc3339("fire_at", "2026-01-02T02:04:05.677Z").unwrap();
        assert!(earlier < stamp);
        assert!(instant_le(&earlier, &stamp).unwrap());
        assert!(!instant_le(&stamp, &earlier).unwrap());
    }

    #[test]
    fn add_and_between_count_seconds_including_backwards() {
        let start = "2026-01-02T02:04:05.000Z";
        let later = add_seconds(start, 90).unwrap();
        assert_eq!(later, "2026-01-02T02:05:35.000Z");
        assert_eq!(seconds_between(start, &later).unwrap(), 90);
        assert_eq!(seconds_between(&later, start).unwrap(), -90);
    }

    #[test]
    fn rejects_a_value_that_is_not_rfc3339() {
        let err = parse_utc("fire_at", "tomorrow").unwrap_err();
        let message = err.to_string();
        assert!(message.contains("fire_at"), "{message}");
        assert!(message.contains("RFC3339"), "{message}");
    }
}
