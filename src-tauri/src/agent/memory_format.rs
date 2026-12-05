//! Character budget for memories pasted into a role prompt.
//!
//! No crate dependencies, so `rustc --test` covers the budget without
//! building the Tauri app. `memory_recall` maps hub records into [`RecallHit`]
//! and back out to the IPC type.

#[derive(Debug, Clone, PartialEq)]
pub struct RecallHit {
    pub id: String,
    pub title: Option<String>,
    pub body: String,
    pub scope: String,
    pub tier: String,
    pub score: f32,
}

/// Keep a prefix of `hits` whose rendered size fits in `budget` characters.
/// A hit that does not fit is dropped, and so is everything after it. A body
/// that fits only in part is cut on a char boundary and marked with `…`.
pub fn fit_to_budget(hits: Vec<RecallHit>, budget: usize) -> Vec<RecallHit> {
    let mut remaining = budget;
    let mut recalled = Vec::new();
    for mut hit in hits {
        let overhead = hit.title.as_ref().map_or(0, |title| title.chars().count()) + 80;
        if remaining <= overhead {
            break;
        }
        hit.body = truncate(&hit.body, remaining - overhead);
        remaining = remaining.saturating_sub(overhead + hit.body.chars().count());
        recalled.push(hit);
    }
    recalled
}

pub fn format_prompt(memories: &[RecallHit]) -> String {
    memories
        .iter()
        .enumerate()
        .map(|(index, memory)| {
            format!(
                "{}. [{} / {}, score {:.3}] {}\n{}",
                index + 1,
                memory.scope,
                memory.tier,
                memory.score,
                memory.title.as_deref().unwrap_or("Untitled memory"),
                memory.body
            )
        })
        .collect::<Vec<_>>()
        .join("\n\n")
}

fn truncate(value: &str, max_chars: usize) -> String {
    let mut truncated: String = value.chars().take(max_chars).collect();
    if value.chars().count() > max_chars {
        truncated.push('…');
    }
    truncated
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hit(title: Option<&str>, body: &str) -> RecallHit {
        RecallHit {
            id: "m1".into(),
            title: title.map(str::to_string),
            body: body.into(),
            scope: "workspace".into(),
            tier: "episodic".into(),
            score: 0.5,
        }
    }

    #[test]
    fn drops_a_hit_that_does_not_fit_and_everything_after_it() {
        let fitted = fit_to_budget(vec![hit(None, "hi"), hit(Some("second"), "more")], 100);
        assert_eq!(fitted.len(), 1);
        assert_eq!(fitted[0].body, "hi");
    }

    #[test]
    fn an_empty_budget_keeps_nothing() {
        assert!(fit_to_budget(vec![hit(None, "hi")], 80).is_empty());
    }

    #[test]
    fn truncates_on_char_boundaries_and_marks_the_cut() {
        let fitted = fit_to_budget(vec![hit(None, "héllo-world")], 84);
        // overhead is 80, so the body is allowed 4 chars plus the ellipsis.
        assert_eq!(fitted[0].body, "héll…");
        assert!(fitted[0].body.is_char_boundary(fitted[0].body.len()));
    }

    #[test]
    fn prompt_uses_untitled_and_three_decimal_scores() {
        let text = format_prompt(&[hit(None, "body")]);
        assert_eq!(
            text,
            "1. [workspace / episodic, score 0.500] Untitled memory\nbody"
        );
    }
}
