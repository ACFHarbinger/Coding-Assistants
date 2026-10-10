# Skill: Debug a Replay Divergence

Use when the same seed gives different replay logs across runs or machines.

1. Reproduce: run the same seed three times and diff the logs byte-for-byte. Note the first differing line.
2. Find the subsystem that owns the draw at that point. Check that it uses its own PRNG stream.
3. Look for hidden inputs: wall-clock time, unseeded RNG, uninitialised memory, iteration over `unordered_*` containers, pointer-address ordering.
4. Write a ctest case that reproduces the divergence with the failing seed, then fix it.
5. Re-run the three-run comparison on the fixed build. Gate G2 says stop feature work until logs are deterministic.
