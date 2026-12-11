"""Provider quotas, provider health and harness spend parsing (lane P9).

| Module | Ported from |
| --- | --- |
| ``values`` | serde ``Value`` reads and Rust number rules |
| ``deps`` | the injectable transport, process runner, secret lookup and home |
| ``model`` | ``ProviderQuota`` and its parts |
| ``quota/*`` | ``commands/quota/*.rs`` |
| ``quotas`` | ``commands/quota/quotas.rs`` (composition, refresh, snapshot row) |
| ``health`` | ``commands/health/*.rs`` |
| ``spend/*`` | ``harness/*_spend.rs`` |
| ``usage_store`` | ``crates/hub/src/store/policies/{provider_usage,quota_snapshot}.rs`` |

Nothing here reaches the network or a process except through ``Deps``; tests use
``Deps.offline``.
"""
