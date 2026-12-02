/**
 * Replay scrubber for the topology switcher (#385). Nothing moves until the
 * user presses Play, steps, or drags. A drag commits to the charts at most
 * once per `REPLAY_TICK_MS`; the thumb itself follows the pointer.
 */
import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { ProvenanceBadge } from "../../../common/telemetry/gauges";
import { hubWindowLabel, type HubWindowPreset } from "../../../common/telemetry/orion/hubWindow";
import { formatMarkValue, orionMarkProps, useOrionInteraction } from "../../../common/telemetry/orion/interaction";
import { nocCardDenseStyle } from "../../../common/telemetry/panel";
import { NOC_COLORS, NOC_SURFACES } from "../../../common/telemetry/tokens";
import { replayCursorLabel, replayStepMark, REPLAY_TICK_MS, REPLAY_TICKS_PER_STEP, throttleLatest } from "./replayTimeline";
import { partialListsLabel, type TopologyCoverage } from "./topologyTypes";
import type { TopologyReplayControls } from "./useTopologyReplay";

const buttonStyle: CSSProperties = {
  background: "transparent",
  border: `1px solid ${NOC_SURFACES.border}`,
  borderRadius: "4px",
  padding: "0.15rem 0.5rem",
  color: NOC_SURFACES.textPrimary,
  fontSize: "0.72rem",
  cursor: "pointer",
};

export function ReplayScrubber({ replay, coverage, windowPreset }: { replay: TopologyReplayControls; coverage: TopologyCoverage; windowPreset: HubWindowPreset }) {
  const interaction = useOrionInteraction();
  const { timeline, position, playing, reducedMotion, cursor } = replay;
  const last = timeline.steps.length - 1;
  const [thumb, setThumb] = useState<number | null>(null);
  const seekRef = useRef(replay.seek);
  useEffect(() => {
    seekRef.current = replay.seek;
  });
  const commit = useMemo(
    () =>
      throttleLatest((p: number) => {
        seekRef.current(p);
        setThumb((t) => (t === p ? null : t));
      }, REPLAY_TICK_MS),
    [],
  );
  useEffect(() => () => commit.cancel(), [commit]);

  const index = position === null ? null : Math.floor(position);
  const mark = index === null ? null : replayStepMark(timeline, index, coverage, windowPreset);
  const markProps = orionMarkProps(mark, interaction);
  const windowLabel = hubWindowLabel(windowPreset);
  const lists = partialListsLabel(coverage);
  const readout =
    index === null || cursor === null
      ? last < 1
        ? `No ${lists ? "loaded " : ""}messages or wakes in the ${windowLabel} to replay.`
        : `Live · press Play or drag to replay ${timeline.events.toLocaleString()} loaded events in the ${windowLabel}.`
      : `${index === 0 ? "Window start" : `Step ${index} of ${last}`} · as of ${replayCursorLabel(cursor)}${index > 0 ? ` · ${timeline.steps[index].summary}` : ""}`;
  const notes = [
    timeline.bucketed ? `Steps are ${windowLabel} buckets, not single events.` : null,
    lists ? `Walks loaded rows only: older in-window ${lists} are not loaded.` : null,
    reducedMotion ? "Reduced motion: Play is off; step or drag to change the moment." : null,
    "Agents, lifetime metrics, budgets, and open tasks stay current.",
  ].filter(Boolean);

  return (
    <div data-testid="orion-replay-scrubber" role="group" aria-label="Timeline replay" style={{ ...nocCardDenseStyle, display: "flex", flexDirection: "column", gap: "0.4rem" }}>
      <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", flexWrap: "wrap" }}>
        <button
          type="button"
          className="noc-focusable"
          aria-label={playing ? "Pause replay" : "Play replay"}
          disabled={!playing && (reducedMotion || last < 1)}
          title={reducedMotion ? "Reduced motion is on: step or drag instead" : undefined}
          onClick={playing ? replay.pause : replay.play}
          style={buttonStyle}
        >
          {playing ? "Pause" : "Play"}
        </button>
        <button type="button" className="noc-focusable" aria-label="Previous step" disabled={last < 1 || position === 0} onClick={() => replay.step(-1)} style={buttonStyle}>
          {"‹"}
        </button>
        <button type="button" className="noc-focusable" aria-label="Next step" disabled={last < 1 || position === null || position >= last} onClick={() => replay.step(1)} style={buttonStyle}>
          {"›"}
        </button>
        <input
          type="range"
          className="noc-focusable"
          aria-label="Replay position"
          aria-valuetext={readout}
          min={0}
          max={Math.max(1, last)}
          step={reducedMotion ? 1 : 1 / REPLAY_TICKS_PER_STEP}
          value={thumb ?? position ?? Math.max(1, last)}
          disabled={last < 1}
          onChange={(evt) => {
            const p = Number(evt.target.value);
            setThumb(p);
            commit.call(p);
          }}
          style={{ flex: 1, minWidth: "8rem", accentColor: NOC_COLORS.cyan }}
        />
        <button
          type="button"
          className="noc-focusable"
          aria-label="Back to live"
          disabled={position === null}
          onClick={() => {
            commit.cancel();
            setThumb(null);
            replay.live();
          }}
          style={buttonStyle}
        >
          Live
        </button>
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.6rem", flexWrap: "wrap", fontSize: "0.72rem" }}>
        <span data-testid="orion-replay-readout" className="tabular-nums" style={{ color: NOC_SURFACES.textPrimary }}>
          {readout}
        </span>
        {mark && (
          <button
            type="button"
            {...markProps}
            data-testid="orion-replay-step"
            className="noc-focusable tabular-nums"
            aria-label={`${mark.label}: ${formatMarkValue(mark)} (${mark.bucket})`}
            style={{ ...buttonStyle, display: "inline-flex", alignItems: "center", gap: "0.4rem", color: NOC_COLORS.cyan }}
          >
            {formatMarkValue(mark)}
            <ProvenanceBadge provenance={mark.provenance} />
          </button>
        )}
      </div>
      <span style={{ fontSize: "0.68rem", color: NOC_SURFACES.textMuted }}>{notes.join(" ")}</span>
    </div>
  );
}
