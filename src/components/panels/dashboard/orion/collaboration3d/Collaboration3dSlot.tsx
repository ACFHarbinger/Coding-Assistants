/**
 * Loads the 3D collaboration view on demand (#387) so `three` stays out of
 * the main bundle until this topology tab is selected.
 */
import { lazy, Suspense } from "react";
import type { TopologyViewContext } from "../topologyTypes";

const Collaboration3dView = lazy(() =>
  import("./Collaboration3dView").then((mod) => ({ default: mod.Collaboration3dView })),
);

export function Collaboration3dSlot({ ctx }: { ctx: TopologyViewContext }) {
  return (
    <Suspense fallback={<p role="status">Loading the 3D collaboration view.</p>}>
      <Collaboration3dView ctx={ctx} />
    </Suspense>
  );
}
