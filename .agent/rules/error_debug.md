# Error & Debug Rules

- Reproduce first, with the exact seed, action sequence, or Godot output. Do not work from a paraphrase.
- For a `rules_core` bug, write the failing ctest case before fixing it. For a presentation bug, write a smoke assertion before fixing it.
- Check the two most common causes first: nondeterminism (a hidden input, or a shared RNG stream) and an allocation or parse in the hot path.
- Never swallow an error silently. In `rules_core`, return an explicit error or assert in debug builds. In GDScript, `push_error` with context.
- If a bug depends on a specific Godot version or platform, say which one you used. Do not claim "cannot reproduce" without listing what you tried.
