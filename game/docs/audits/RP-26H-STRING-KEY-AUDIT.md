# RP-26H String Key Audit — RP-26I corrections

Date: 2026-10-30. Source reviewed: `ecc0a77`, after RP-26B.

## Reproduced counts

`strings.csv` contains 230 keys. `check_tr_keys.py` finds 126 unique static
GDScript keys, including literals assigned to variables. The corrected audit
also reads Control scene text properties and finds 127 distinct CSV references
(the additional key is `card.format.cost_default`). The remaining 103 keys
are **not statically referenced**, not proven unused. The corrected dynamic
call heuristic reports 34 candidate lines across scripts and tests.

The original audit tool printed 102 used / 128 unused, contrary to its report's
126 / 104. It skipped card literals, missed scene text keys, counted `str()`
as `tr()`, and counted some matching lines twice. Its 156 count was not a
count of dynamic translation calls. Regression tests now cover those cases.

No keys were removed. `card.energy` is the actual Energy card's name and is
required dynamically by the catalog. `card.card` is not a CSV key at this
revision. `battle.card` has no identified static use; keep it until runtime
usage is proven absent. None of these is a safe deletion based on the old
report alone. All six RP-25I format keys have literal script or scene references.

## Dynamic families and existing validation

| Family | Runtime source | Coverage |
| --- | --- | --- |
| `card.<id>` / `.text` | card frame and catalog ids | `check_card_strings.py`; missing id and real P-A/P-B tests |
| `card.<id>_<face>.text` | CardFace, composure/abandon | missing abandon-face regression in `test_check_card_strings.py`; P-B smoke checks both faces |
| `card.effect.<type>` | catalog effect rows from both faces | missing effect regression and live catalog checker |
| `card.target.<target>` | catalog targets, self default | required_keys in the card checker; supported catalog checked in CI |
| `battle.allure.band.<band>` | rail and condition presentation | existing literal keys plus fight-outcome and rail smokes |
| intent, encounter, stance names | selected from explicit literal key branches | static checker sees the held literals; enemy/fight/P-B smokes cover presentation |

The reported dynamic encounter concatenation does not exist: encounter names
are selected by a literal-key match and fight-index fallback. Dynamic-call
candidate locations from the audit still need inspection; the heuristic is
not a GDScript interpreter, does not resolve variables or prove reachability,
and may see text inside strings or multiline calls.

## Missing-translation fallbacks

Calling `tr()` does **not** prevent raw keys from reaching the UI: Godot returns
the key when a translation is missing. `CardFace.face_text` detects a missing
face translation, then returns JSON face text (or the base translation if no
face exists). Other card names, effects and target labels use ordinary
translation lookup and can show a raw key for unsupported/missing content.
The live key/card-family checkers protect the supported catalog; they do not
prove fallback safety for arbitrary future data. No missing required key was
found in the current catalog. No fallback behavior was changed in this review.

## Reproduce

```bash
python3 game/tools/i18n/audit_string_keys.py
python3 game/tools/i18n/check_tr_keys.py
python3 game/tools/i18n/check_card_strings.py
python3 -m unittest game.tests.tools.test_audit_string_keys game.tests.tools.test_check_card_strings -v
```

No translation, locale, card text, or rule change was introduced.
