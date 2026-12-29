import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, HashRouter } from "react-router-dom";
import "./i18n";
import "./style.css";
import App from "./App";

// GitHub Pages serves one page, so there the address of a screen goes after #
const Router = process.env.REACT_APP_STATIC_DEMO ? HashRouter : BrowserRouter;

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <Router>
      <App />
    </Router>
  </React.StrictMode>
);
