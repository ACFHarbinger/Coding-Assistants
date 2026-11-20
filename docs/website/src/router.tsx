import { createRoutesFromElements, Route } from "react-router-dom";
import { createAppRouter } from "./libraries/router/createAppRouter";
import { searchIndex } from "./nav.generated";
import App from "./frameworks/react/App";
import DocPage from "./frameworks/react/views/DocPage";
import DashboardRequirementsView from "./frameworks/react/views/DashboardRequirementsView";
import DashboardView from "./frameworks/react/views/DashboardView";
import RunHistoryView from "./frameworks/react/views/RunHistoryView";
import CiStatusView from "./frameworks/react/views/CiStatusView";
import PlaytestNotesView from "./frameworks/react/views/PlaytestNotesView";
import LoreMapView from "./frameworks/react/views/LoreMapView";
import UnitVisualizerView from "./frameworks/react/views/UnitVisualizerView";

const router = createAppRouter({
  routes: createRoutesFromElements(
    <Route path="/" element={<App />}>
      <Route path="dashboard" element={<DashboardView />} />
      <Route path="dashboard/runs" element={<RunHistoryView />} />
      <Route path="dashboard/ci" element={<CiStatusView />} />
      <Route path="dashboard/playtest" element={<PlaytestNotesView />} />
      <Route path="dashboard/lore-map" element={<LoreMapView />} />
      <Route path="dashboard/visualizer" element={<UnitVisualizerView />} />
      <Route path="dashboard/requirements" element={<DashboardRequirementsView />} />
      <Route path="*" element={<DocPage />} />
    </Route>
  ),
});

export function findPageBySource(source: string) {
  return searchIndex.find((p) => p.source === source);
}

export default router;
