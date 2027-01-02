import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, HashRouter } from "react-router-dom";
import { firstLanguage, speak } from "./i18n";
import "./style.css";
import App from "./App";

// GitHub Pages serves one page, so there the address of a screen goes after #
const Router = import.meta.env.MODE === "demo" ? HashRouter : BrowserRouter;

// the first drawing is already in the language of the reader. Without its texts the page stays in English
speak(firstLanguage()).catch(() => {}).then(() => createRoot(document.getElementById("root")).render(
  <StrictMode>
    <Router>
      <App />
    </Router>
  </StrictMode>
));
