//! Pure classification of one model turn after the write bridge.
//!
//! The interactive loop in `orchestrator` applies this order and no other:
//! `[[ASK_USER]]` wins even when a later or earlier marker is present, then
//! a parsed `[[SUBORCH:…]]` (the caller reports whether one parsed), then
//! `[[ASK_AGENT:…]]`. Anything else ends the turn. This file has no crate
//! dependencies so `rustc --test` can run it without building the Tauri app.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AskAgent<'a> {
    Call { role: &'a str, question: &'a str },
    Malformed,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Continuation<'a> {
    AskUser(&'a str),
    Suborch,
    AskAgent(AskAgent<'a>),
    Finished,
}

const ASK_USER: &str = "[[ASK_USER]]";
const ASK_AGENT: &str = "[[ASK_AGENT:";

pub fn ask_user_question(response: &str) -> Option<&str> {
    let pos = response.find(ASK_USER)?;
    Some(response[pos + ASK_USER.len()..].trim())
}

pub fn ask_agent(response: &str) -> Option<AskAgent<'_>> {
    let pos = response.find(ASK_AGENT)?;
    let rest = &response[pos + ASK_AGENT.len()..];
    Some(match rest.find("]]") {
        Some(end) => AskAgent::Call {
            role: &rest[..end],
            question: rest[end + 2..].trim(),
        },
        None => AskAgent::Malformed,
    })
}

/// `has_suborch` is `suborch::parse(response).is_some()`. Sub-orchestrator
/// parsing stays in that module; only the precedence lives here.
pub fn continuation(response: &str, has_suborch: bool) -> Continuation<'_> {
    if let Some(question) = ask_user_question(response) {
        return Continuation::AskUser(question);
    }
    if has_suborch {
        return Continuation::Suborch;
    }
    if let Some(agent) = ask_agent(response) {
        return Continuation::AskAgent(agent);
    }
    Continuation::Finished
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ask_user_wins_over_a_suborch_and_an_ask_agent() {
        let response =
            "[[ASK_AGENT:Reviewer]] look\n[[SUBORCH:Router]] classify\n[[ASK_USER]]\nWhich file?";
        assert_eq!(
            continuation(response, true),
            Continuation::AskUser("Which file?")
        );
    }

    #[test]
    fn empty_ask_user_is_still_an_ask_user() {
        assert_eq!(
            continuation("done\n[[ASK_USER]]   ", false),
            Continuation::AskUser("")
        );
    }

    #[test]
    fn suborch_wins_over_ask_agent_when_the_caller_parsed_one() {
        let response = "[[ASK_AGENT:Reviewer]] hi\n[[SUBORCH:Router]] classify";
        assert_eq!(continuation(response, true), Continuation::Suborch);
        assert_eq!(
            continuation(response, false),
            Continuation::AskAgent(AskAgent::Call {
                role: "Reviewer",
                question: "hi\n[[SUBORCH:Router]] classify",
            })
        );
    }

    #[test]
    fn ask_agent_reads_role_and_trimmed_question() {
        assert_eq!(
            ask_agent("note\n[[ASK_AGENT:Writer]]  draft the notes  ").unwrap(),
            AskAgent::Call {
                role: "Writer",
                question: "draft the notes",
            }
        );
    }

    #[test]
    fn unclosed_ask_agent_is_malformed_and_does_not_finish_the_turn() {
        assert_eq!(
            continuation("[[ASK_AGENT:Writer] forgot the closer", false),
            Continuation::AskAgent(AskAgent::Malformed)
        );
    }

    #[test]
    fn prose_finishes_the_turn() {
        assert_eq!(
            continuation("WRITE: notes.txt means overwrite, in prose.", false),
            Continuation::Finished
        );
        assert!(ask_user_question("no marker").is_none());
        assert!(ask_agent("no marker").is_none());
    }
}
