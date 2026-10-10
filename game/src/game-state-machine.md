# Shared game state machine (spec, not code)

The Android client implements this state shape — see
[`game/README.md`](../README.md) for why there's no compiled shared module
yet. If you change its states/transitions, mirror them here. (The iOS
client, which held the reference implementation, was removed on 2026-10-10.)

## States

| State | Android (`GameEngine`/`GameState`) |
| --- | --- |
| Menu | *(implicit: no `GameView` attached)* |
| Playing | `GameView` attached, `GameLoop.running == true` |
| Paused | `GameLoop.running == false`, state retained |
| Game Over | *(not yet modeled — Android has no scoring-end condition today)* |

## Transitions

```
Menu    --startNewGame()--> Playing
Playing --pause()---------> Paused
Paused  --resume()--------> Playing
Playing --endGame()-------> GameOver
GameOver--returnToMenu()--> Menu
```

## Known asymmetry

Android's `GameEngine` currently only tracks a single bouncing `Ball` and has
no win/lose condition, so it has no real "Game Over" state yet — the table
above marks that explicitly rather than pretending parity that doesn't exist.
Bringing Android's state machine to the full spec above is tracked in
the archived Mobile Fortress `shared_core` roadmap (in git history).
