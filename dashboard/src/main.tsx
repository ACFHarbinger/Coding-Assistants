import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { initControl } from "./api";
import { App } from "./App";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("missing root");
void initControl().then(() => {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
});
