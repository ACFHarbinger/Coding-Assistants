import { afterEach, describe, expect, it, vi } from "vitest";
import { controlBase, DEFAULT_CONTROL_URL } from "../src/api";

// initControl imports Tauri and must stay uncalled; these cases use controlBase only.
afterEach(() => {
  vi.unstubAllEnvs();
});

describe("control URL loopback", () => {
  it("uses http://127.0.0.1:8877 when VITE_CONTROL_URL is unset", () => {
    expect(import.meta.env.VITE_CONTROL_URL).toBeFalsy();
    expect(DEFAULT_CONTROL_URL).toBe("http://127.0.0.1:8877");
    expect(controlBase()).toBe("http://127.0.0.1:8877");
  });

  it("accepts localhost and 127.0.0.1 and returns the origin", () => {
    vi.stubEnv("VITE_CONTROL_URL", "https://localhost:9443/desk");
    expect(controlBase()).toBe("https://localhost:9443");
    vi.stubEnv("VITE_CONTROL_URL", "http://127.0.0.1:8877/path");
    expect(controlBase()).toBe("http://127.0.0.1:8877");
  });

  it("rejects a non-loopback host, a non-http protocol, and credentials or a query", () => {
    vi.stubEnv("VITE_CONTROL_URL", "http://example.com:8877");
    expect(() => controlBase()).toThrow(/loopback/);
    vi.stubEnv("VITE_CONTROL_URL", "ftp://127.0.0.1:8877");
    expect(() => controlBase()).toThrow(/http or https/);
    vi.stubEnv("VITE_CONTROL_URL", "http://user:secret@127.0.0.1:8877");
    expect(() => controlBase()).toThrow(/credentials or a query/);
    vi.stubEnv("VITE_CONTROL_URL", "http://127.0.0.1:8877?token=1");
    expect(() => controlBase()).toThrow(/credentials or a query/);
    vi.stubEnv("VITE_CONTROL_URL", "http://127.0.0.1:8877#frag");
    expect(() => controlBase()).toThrow(/credentials or a query/);
  });
});
