//! A small blocking HTTP/1.1 client for CA control, on `std::net` only.
//!
//! Control listens on plain HTTP (loopback by default), answers JSON, and
//! closes each connection, so one request per connection is enough. Errors
//! come back as `{"error": message}` with the status of the refusal.

use super::ControlError;
use serde::de::DeserializeOwned;
use serde_json::Value;
use std::io::{Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::time::Duration;

/// Default control address (`ca control serve` listens on 8878).
pub const DEFAULT_CONTROL_URL: &str = "http://127.0.0.1:8878";

const CONNECT_TIMEOUT: Duration = Duration::from_secs(3);
const IO_TIMEOUT: Duration = Duration::from_secs(30);
const MAX_RESPONSE: usize = 64 * 1024 * 1024;

/// Where control lives and how to authenticate. The token is never logged.
#[derive(Clone)]
pub struct ControlConfig {
    pub url: String,
    pub token: Option<String>,
}

impl std::fmt::Debug for ControlConfig {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("ControlConfig")
            .field("url", &self.url)
            .field("token", &self.token.as_ref().map(|_| "<set>"))
            .finish()
    }
}

impl ControlConfig {
    pub fn new(url: impl Into<String>, token: Option<String>) -> Self {
        Self {
            url: url.into(),
            token: token.filter(|t| !t.trim().is_empty()),
        }
    }

    /// `CA_CONTROL_URL` (default [`DEFAULT_CONTROL_URL`]) and `CA_CONTROL_TOKEN`.
    pub fn from_env() -> Self {
        let url = std::env::var("CA_CONTROL_URL")
            .ok()
            .filter(|u| !u.trim().is_empty())
            .unwrap_or_else(|| DEFAULT_CONTROL_URL.to_string());
        Self::new(url, std::env::var("CA_CONTROL_TOKEN").ok())
    }
}

/// The parsed base URL: `http://host[:port][/prefix]`.
#[derive(Debug, Clone, PartialEq, Eq)]
struct Endpoint {
    host: String,
    port: u16,
    prefix: String,
}

fn parse_url(url: &str) -> Result<Endpoint, ControlError> {
    let bad = |why: &str| ControlError::Unreachable(format!("bad control URL {url:?}: {why}"));
    let rest = url
        .trim()
        .strip_prefix("http://")
        .ok_or_else(|| bad("only http:// is supported"))?;
    let (authority, prefix) = match rest.find('/') {
        Some(i) => (&rest[..i], rest[i..].trim_end_matches('/').to_string()),
        None => (rest, String::new()),
    };
    if authority.is_empty() {
        return Err(bad("missing host"));
    }
    let (host, port) = if let Some(v6) = authority.strip_prefix('[') {
        let end = v6.find(']').ok_or_else(|| bad("unclosed [ in host"))?;
        let port = match &v6[end + 1..] {
            "" => 80,
            p => p
                .strip_prefix(':')
                .and_then(|p| p.parse().ok())
                .ok_or_else(|| bad("bad port"))?,
        };
        (format!("[{}]", &v6[..end]), port)
    } else {
        match authority.rsplit_once(':') {
            Some((h, p)) => (h.to_string(), p.parse().map_err(|_| bad("bad port"))?),
            None => (authority.to_string(), 80),
        }
    };
    Ok(Endpoint { host, port, prefix })
}

/// Percent-encode a query value: unreserved characters stay, everything else
/// (including `+`, which a form decoder reads as a space) becomes `%XX`.
pub fn encode_query_value(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    for byte in value.bytes() {
        if byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'.' | b'_' | b'~') {
            out.push(byte as char);
        } else {
            out.push_str(&format!("%{byte:02X}"));
        }
    }
    out
}

/// Percent-encode one path segment (message and memory ids go in the path).
pub fn encode_path_segment(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    for byte in value.bytes() {
        if byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'.' | b'_' | b'~' | b':') {
            out.push(byte as char);
        } else {
            out.push_str(&format!("%{byte:02X}"));
        }
    }
    out
}

/// One answer from control.
#[derive(Debug, Clone)]
pub struct Response {
    pub status: u16,
    pub body: Vec<u8>,
}

/// Blocking JSON-over-HTTP client for one control base URL.
#[derive(Debug, Clone)]
pub struct ControlClient {
    config: ControlConfig,
}

impl ControlClient {
    pub fn new(config: ControlConfig) -> Self {
        Self { config }
    }

    pub fn url(&self) -> &str {
        &self.config.url
    }

    /// `GET path?query`, decoded as `T`. `name` is the hub function this serves.
    pub fn get<T: DeserializeOwned>(
        &self,
        name: &'static str,
        path: &str,
        query: &[(&str, Option<String>)],
    ) -> Result<T, ControlError> {
        let target = with_query(path, query);
        decode(name, self.request("GET", &target, None)?)
    }

    /// `method path` with a JSON body, decoded as `T`.
    pub fn send<T: DeserializeOwned>(
        &self,
        name: &'static str,
        method: &str,
        path: &str,
        query: &[(&str, Option<String>)],
        body: Option<&Value>,
    ) -> Result<T, ControlError> {
        let target = with_query(path, query);
        decode(name, self.request(method, &target, body)?)
    }

    /// Send one request and read the whole answer.
    pub fn request(
        &self,
        method: &str,
        target: &str,
        body: Option<&Value>,
    ) -> Result<Response, ControlError> {
        let endpoint = parse_url(&self.config.url)?;
        let unreachable =
            |e: std::io::Error| ControlError::Unreachable(format!("{}: {e}", self.config.url));
        let host = endpoint.host.trim_start_matches('[').trim_end_matches(']');
        let addrs: Vec<_> = (host, endpoint.port)
            .to_socket_addrs()
            .map_err(unreachable)?
            .collect();
        let mut last = None;
        let mut stream = None;
        for addr in addrs {
            match TcpStream::connect_timeout(&addr, CONNECT_TIMEOUT) {
                Ok(s) => {
                    stream = Some(s);
                    break;
                }
                Err(e) => last = Some(e),
            }
        }
        let mut stream = stream.ok_or_else(|| {
            unreachable(last.unwrap_or_else(|| std::io::Error::other("no address")))
        })?;
        stream
            .set_read_timeout(Some(IO_TIMEOUT))
            .map_err(unreachable)?;
        stream
            .set_write_timeout(Some(IO_TIMEOUT))
            .map_err(unreachable)?;

        let payload = match body {
            Some(value) => serde_json::to_vec(value)
                .map_err(|e| ControlError::BadResponse(format!("encode body: {e}")))?,
            None if matches!(method, "POST" | "PUT" | "PATCH") => b"{}".to_vec(),
            None => Vec::new(),
        };
        let mut head = format!(
            "{method} {}{target} HTTP/1.1\r\nHost: {}:{}\r\nAccept: application/json\r\nUser-Agent: ca-tui\r\nConnection: close\r\n",
            endpoint.prefix, endpoint.host, endpoint.port
        );
        if let Some(token) = &self.config.token {
            head.push_str(&format!("Authorization: Bearer {token}\r\n"));
        }
        if !payload.is_empty() || matches!(method, "POST" | "PUT" | "PATCH") {
            head.push_str("Content-Type: application/json\r\n");
            head.push_str(&format!("Content-Length: {}\r\n", payload.len()));
        }
        head.push_str("\r\n");
        stream.write_all(head.as_bytes()).map_err(unreachable)?;
        stream.write_all(&payload).map_err(unreachable)?;
        stream.flush().map_err(unreachable)?;

        let mut raw = Vec::new();
        stream
            .take(MAX_RESPONSE as u64 + 1)
            .read_to_end(&mut raw)
            .map_err(unreachable)?;
        parse_response(&raw)
    }
}

fn with_query(path: &str, query: &[(&str, Option<String>)]) -> String {
    let pairs: Vec<String> = query
        .iter()
        .filter_map(|(k, v)| v.as_ref().map(|v| format!("{k}={}", encode_query_value(v))))
        .collect();
    if pairs.is_empty() {
        path.to_string()
    } else {
        format!("{path}?{}", pairs.join("&"))
    }
}

fn parse_response(raw: &[u8]) -> Result<Response, ControlError> {
    let bad = |why: &str| ControlError::BadResponse(why.to_string());
    if raw.len() > MAX_RESPONSE {
        return Err(bad("response is too large"));
    }
    let split = raw
        .windows(4)
        .position(|w| w == b"\r\n\r\n")
        .ok_or_else(|| bad("no end of headers"))?;
    let head = std::str::from_utf8(&raw[..split]).map_err(|_| bad("headers are not UTF-8"))?;
    let mut lines = head.split("\r\n");
    let status_line = lines.next().unwrap_or_default();
    let status: u16 = status_line
        .split_whitespace()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .ok_or_else(|| bad("bad status line"))?;
    let mut length = None;
    let mut chunked = false;
    for line in lines {
        if let Some((name, value)) = line.split_once(':') {
            let name = name.trim().to_ascii_lowercase();
            let value = value.trim();
            if name == "content-length" {
                length = value.parse::<usize>().ok();
            } else if name == "transfer-encoding" && value.eq_ignore_ascii_case("chunked") {
                chunked = true;
            }
        }
    }
    let rest = &raw[split + 4..];
    let body = if chunked {
        dechunk(rest).ok_or_else(|| bad("bad chunked body"))?
    } else if let Some(n) = length {
        rest.get(..n)
            .ok_or_else(|| bad("body shorter than Content-Length"))?
            .to_vec()
    } else {
        rest.to_vec()
    };
    Ok(Response { status, body })
}

fn dechunk(mut data: &[u8]) -> Option<Vec<u8>> {
    let mut out = Vec::new();
    loop {
        let end = data.windows(2).position(|w| w == b"\r\n")?;
        let size_text = std::str::from_utf8(&data[..end]).ok()?;
        let size = usize::from_str_radix(size_text.split(';').next()?.trim(), 16).ok()?;
        data = &data[end + 2..];
        if size == 0 {
            return Some(out);
        }
        out.extend_from_slice(data.get(..size)?);
        data = data.get(size + 2..)?;
    }
}

/// Map an answer to `T`, or to the error control gave.
///
/// The router answers an unknown path with exactly `404 {"error": "not found"}`
/// and a known path with the wrong method with 405. Both mean this control does
/// not serve the call yet. A route's own 404 names what is missing
/// (`not found: <id>`) and stays a refusal.
fn decode<T: DeserializeOwned>(name: &'static str, response: Response) -> Result<T, ControlError> {
    if (200..300).contains(&response.status) {
        let text = if response.body.is_empty() {
            b"null".as_slice()
        } else {
            response.body.as_slice()
        };
        return serde_json::from_slice(text)
            .map_err(|e| ControlError::BadResponse(format!("{name}: {e}")));
    }
    let message = serde_json::from_slice::<Value>(&response.body)
        .ok()
        .and_then(|v| v.get("error").and_then(Value::as_str).map(str::to_string))
        .unwrap_or_else(|| String::from_utf8_lossy(&response.body).trim().to_string());
    if response.status == 405 || (response.status == 404 && message == "not found") {
        return Err(ControlError::NotAvailable(name));
    }
    Err(ControlError::Refused {
        status: response.status,
        message,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_hosts_ports_and_prefixes() {
        let e = parse_url("http://127.0.0.1:8878").unwrap();
        assert_eq!(
            (e.host.as_str(), e.port, e.prefix.as_str()),
            ("127.0.0.1", 8878, "")
        );
        let e = parse_url("http://localhost/base/").unwrap();
        assert_eq!(
            (e.host.as_str(), e.port, e.prefix.as_str()),
            ("localhost", 80, "/base")
        );
        let e = parse_url("http://[::1]:9000").unwrap();
        assert_eq!((e.host.as_str(), e.port), ("[::1]", 9000));
        assert!(parse_url("https://127.0.0.1:8878").is_err());
        assert!(parse_url("http://host:notaport").is_err());
    }

    #[test]
    fn query_values_are_percent_encoded() {
        assert_eq!(encode_query_value("500 LoC+x/y"), "500%20LoC%2Bx%2Fy");
        assert_eq!(encode_query_value("session:abc-1"), "session%3Aabc-1");
        assert_eq!(
            with_query(
                "/ca/memory",
                &[("scope", None), ("include_stale", Some("true".into()))]
            ),
            "/ca/memory?include_stale=true"
        );
    }

    #[test]
    fn route_404_and_405_mean_not_available_but_resource_404_is_a_refusal() {
        let answer = |status, body: &str| Response {
            status,
            body: body.as_bytes().to_vec(),
        };
        let missing = decode::<Value>("x", answer(404, r#"{"error": "not found"}"#));
        assert!(matches!(missing, Err(ControlError::NotAvailable("x"))));
        let wrong_method = decode::<Value>("x", answer(405, r#"{"error": "method not allowed"}"#));
        assert!(matches!(wrong_method, Err(ControlError::NotAvailable("x"))));
        let resource = decode::<Value>("x", answer(404, r#"{"error": "not found: abc"}"#));
        match resource {
            Err(ControlError::Refused { status, message }) => {
                assert_eq!((status, message.as_str()), (404, "not found: abc"));
            }
            other => panic!("expected a refusal, got {other:?}"),
        }
    }

    #[test]
    fn chunked_and_sized_bodies_parse() {
        let raw =
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n[1\r\n1\r\n]\r\n0\r\n\r\n";
        assert_eq!(parse_response(raw).unwrap().body, b"[1]");
        let raw = b"HTTP/1.0 201 Created\r\nContent-Length: 2\r\n\r\n{}";
        let r = parse_response(raw).unwrap();
        assert_eq!((r.status, r.body.as_slice()), (201, b"{}".as_slice()));
    }

    #[test]
    fn empty_token_is_not_sent() {
        assert!(ControlConfig::new("http://x", Some("  ".into()))
            .token
            .is_none());
        let shown = format!(
            "{:?}",
            ControlConfig::new("http://x", Some("secret".into()))
        );
        assert!(shown.contains("<set>") && !shown.contains("secret"));
    }
}
