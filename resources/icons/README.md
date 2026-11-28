# Dashboard icon resources (`#219`)

`dashboard_icons.qrc` exposes the existing UI icon set — the SVG files under
`game/art/ui/` (Inkscape work: ability icons, card frames, widgets, badges, map
nodes, feedback controls) — as Qt resources for the native dashboard.

## Why references instead of copies

The `.qrc` lists each SVG **in place** (`<file alias="ui/...">../../../game/art/ui/...</file>`)
rather than copying bytes into `dashboard/resources/icons/`: the game art tree stays the
single source of truth, so an icon updated under `game/art/ui/` is picked up the
next dashboard build with nothing to sync. The dashboard only ever builds from inside the
repo, so the relative `../../../` paths always resolve.

Every alias keeps its path below `game/art/ui/`, e.g.:

| Alias | Source |
| --- | --- |
| `:/ui/icons/charge.svg` | `game/art/ui/icons/charge.svg` |
| `:/ui/feedback/checkbox_checked.svg` | `game/art/ui/feedback/checkbox_checked.svg` |
| `:/ui/map/battle.svg` | `game/art/ui/map/battle.svg` |

## Use

```cpp
// With Qt Widgets, wherever an icon is needed:
button->setIcon(QIcon(":/ui/feedback/checkbox_checked.svg"));
```

The `review_qt` target compiles this file automatically via CMake `AUTORCC` (see
`dashboard/screens/review/CMakeLists.txt`); any other dashboard target can add the same
`.qrc` to its sources the same way.

## Verify / regenerate

`rcc` ships with `qt6-base-dev-tools` (already installed):

```bash
/usr/lib/qt6/libexec/rcc --name dashboard_icons dashboard_icons.qrc -o /tmp/dashboard_icons.rcc
/usr/lib/qt6/libexec/rcc --list dashboard_icons.qrc      # must list every SVG under game/art/ui
```

When icons are added or removed under `game/art/ui/`, regenerate the qrc (from the
repo root):

```bash
{ echo '<!DOCTYPE RCC><RCC version="1.0">'; echo '  <qresource prefix="/">';
  find game/art/ui -name '*.svg' | sort | while read -r f; do
    rel="${f#game/art/ui/}"; echo "    <file alias=\"ui/$rel\">../../../$f</file>";
  done; echo '  </qresource>'; echo '</RCC>'; } > dashboard/resources/icons/dashboard_icons.qrc
```

Verified on 2026-11-25: 101 files, `rcc` compiles to a ~0.9 MB resource.
