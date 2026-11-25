# Extract screen components

`screens/Extract.tsx` is a thin container: it owns all state (mirrored to `extractStore`) and all API calls, and passes plain props down. Components hold no module-level state.

- `ExtractPlayer.tsx`: video element, preview/play-error messages, position + timeline slider (`ExtractPlayerProps`); also exports `RangeControls` (Set Start/End, Go, Clear Range, v0 warning).
- `usePreviewWindow.ts`: hook with the proxy-window state machine (build, poll, window switch, `seekToMs`); owns video refs. Called by the container.
- `SourcePicker.tsx`: source kind, path, Browse, Probe (`sourceKind, sourcePath, busy, onKindChange, onPathChange, onBrowse, onProbe`).
- `ExtractOptions.tsx`: mode, interval, smart method, size, vertical, bit depth, max frames, tier, catalog, GIF fps, output dir (value + `onXChange` per field, `onBrowseOutDir`).
- `ExportPanel.tsx`: Snapshot / Extract Range / Export GIF+MP4, v0 note, status line, export warning.
- `Queue.tsx`: job list, progress, `onRefresh / onViewFrames / onCancel`. `Recents.tsx`: recent configs (`onSelect / onLoad / onQueue`).
- `Gallery.tsx`: kept-frames grid, selection, Send to stitcher (`onSelectionChange / onToggle / onSendToStitcher`).
- Contract: a new feature adds props to one component and wiring in `Extract.tsx`; keep aria-labels and text stable (tests in `dashboard/test/extract.test.tsx` and `file-browser.test.tsx`).
- FileBrowser is rendered by the container (`browsing` state) and its pick is handled in `handleBrowsePick`.
