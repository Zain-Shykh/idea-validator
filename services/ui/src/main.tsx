import { createRoot } from "react-dom/client";
import { gateway } from "./api";
import { App } from "./App";
import { Demo } from "./Demo";
import "./style.css";

declare global {
  interface Window {
    ideaValidator?: { apiBase: string; demoMode?: boolean };
  }
}

const root = createRoot(document.getElementById("root")!);
const config = window.ideaValidator;
try {
  const apiBase = config?.apiBase ?? "";
  const api = gateway(apiBase); // Validate runtime configuration before mounting.
  root.render(config?.demoMode ? <Demo api={api} /> : <App apiBase={apiBase} />);
} catch (err) {
  root.render(<main className="entry"><h1>Idea Validator</h1><p role="alert">{String(err)}</p></main>);
}
