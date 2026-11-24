# Next steps: what I need from you

Thanks for the reviews. Here is what I read from them, then the questions. Everything saves as you go; press **Submit answers** at the end.

## What your verdicts told me

- **Strike idle montage: keep.** You said they are "much better than the measured cut ones". The strike roster is the best idle set so far.
- **Warp attack (measured-cut): maybe.** Better, but "her hand still moves far less than the slash visual effects indicate". The slash is bigger than the arm motion behind it.
- **UI sheets: keep.** Icons, card types and badges all read well to you.
- The block and advance montages have no verdict yet.

## 1. Attack

The warp clip fixed the static hand but the hand under-moves. I see three ways forward.

```ask
{"id": "attack-route", "type": "single", "prompt": "How should we make the attack read?", "options": ["Make the hand move more in the warp (bigger arm swing, shorter slash effect)", "Make an end still for the swing peak and let Wan animate between the two (first/last frame)", "Both: bigger warp now, end still for measured-cut after", "Drop attacks for now and focus on idle loops and UI"], "other": true, "hint": "The warp is fast to iterate (CPU, no GPU). The end-still route needs a still you accept first."}
```

```ask
{"id": "attack-chars", "type": "multi", "prompt": "Which characters should get an attack first?", "options": ["measured-cut", "strike", "block", "advance"], "other": true}
```

```ask
{"id": "end-still-who", "type": "single", "prompt": "If we make end stills, who paints them?", "options": ["You, in Krita (keeps your pixels)", "Me, as a low-denoise local img2img from the lock, for you to accept", "Skip end stills"], "required": false}
```

## 2. Idle clips

```ask
{"id": "strike-keeps", "type": "multi", "prompt": "Which strike takes do you want promoted as keepers? (labels as on the montage)", "options": ["alert s7", "alert s11", "alert s23", "alert s42", "breeze s7", "breeze s11", "breeze s23", "breeze s42"], "other": true, "required": false, "hint": "Leave empty if you only liked the set in general. Each keeper gets a manifest row."}
```

```ask
{"id": "other-montages", "type": "single", "prompt": "Block and advance montages: have you watched them?", "options": ["Yes, and I will send verdicts in the Review screen", "Not yet, I will do it later", "I'd rather skip these two characters for now"]}
```

```ask
{"id": "montage-useful", "type": "scale", "prompt": "How useful were the montages (8 takes side by side) compared with one video per task?", "min": 1, "max": 5, "low_label": "Worse", "high_label": "Much better"}
```

## 3. Game UI

You can run Godot here, so I can wire and test UI changes myself now.

```ask
{"id": "ui-wire", "type": "multi", "prompt": "Which UI changes should I wire into the game and test with Godot?", "options": ["Battle HUD: HP, energy and pile icons (existing art)", "Enemy intent glyphs and amount badge", "Stance and allure rails with icons", "Widget theme on the result panel, settings and first-run notice", "Map route lines and node states"], "other": true, "hint": "Existing art only; no new art is needed for the first one."}
```

```ask
{"id": "promote", "type": "single", "prompt": "Should Mistral lock (promote) all the draft UI rows you kept: 48 icons, map and relic icons, card back and pips?", "options": ["Yes, lock everything you kept", "Lock only the icons", "Not yet, I want one more look"], "other": true}
```

```ask
{"id": "emblems", "type": "single", "prompt": "The card-type emblems (attack, skill, power) are first drafts. The skill one reads like an infinity ribbon. What now?", "options": ["Good enough, keep them", "Redraw skill as a real knot", "Redraw all three"]}
```

## 4. GPU time

```ask
{"id": "gpu", "type": "multi", "prompt": "If I get the GPU go-ahead, what should I generate first?", "options": ["Extra idle seeds for the best strike prompts", "Idle clips for new locked characters (tell me which below)", "A first attack from an accepted end still", "Nothing yet"], "other": true}
```

## 5. Anything else

```ask
{"id": "free", "type": "text", "prompt": "Anything you want to add, change or stop? Write as much as you like.", "required": false}
```
