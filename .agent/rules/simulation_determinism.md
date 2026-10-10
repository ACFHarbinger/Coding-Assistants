# Simulation Determinism & Performance (`rules_core`)

Replaces the old Android frame-loop rules. The rule is the same one the roadmap uses for gates G2 and G3: the same seed must give byte-identical replay logs, and `rp_sim` must run at least 1,000 complete games per minute on one core.

## Determinism

- Every random draw comes from a seeded PRNG stream owned by one subsystem (SplitMix64 streams already in `rules_core`). Do not share a stream between subsystems; adding a draw in one subsystem must not change another subsystem's sequence.
- No wall-clock time, no `rand()`, no thread-local randomness, no address-dependent ordering inside `rules_core`.
- Replay logs are written in the same order every run. Iterate containers in insertion or index order, not hash order.
- A determinism test runs the same seed three times and compares logs byte-for-byte (see the gate G2 pass criterion).

## Performance

- No heap allocation per `step()` call in the hot path. Pre-reserve state and log buffers; reuse them between games.
- Parse card JSON once at load time. Never parse JSON inside a step or game loop.
- If throughput is below 1,000 games/min, profile first. The usual causes are allocation per step and JSON parsed per game (roadmap week 2, gate G2 "on failure").
- Do not optimise with unsafe shortcuts that change results. Speed-ups must keep the replay logs identical.

## Anti-patterns

```cpp
// WRONG: allocates and reads the clock inside the step
State step(State s, Action a) {
    auto log = std::vector<Event>{};              // allocation every call
    auto now = std::chrono::steady_clock::now();  // non-deterministic
    ...
}

// CORRECT: buffers are passed in or reused; the step has no hidden inputs
void step(State& s, Action a, ReplayLog& log, Rng& combatRng);
```
