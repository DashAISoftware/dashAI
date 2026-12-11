import React from "react";
import ReactDOM from "react-dom/client";
import "./styles/geist-font.css";
import "./index.css";
import CssBaseline from "@mui/material/CssBaseline";
import App from "./App";
import { SnackbarProvider } from "notistack";
import { CustomThemeProvider } from "./contexts/ThemeContext";
import { i18nReady } from "./utils/i18n";
import { startLaunchSession } from "./api/api";

const root = ReactDOM.createRoot(document.getElementById("root"));

const renderApp = () =>
  root.render(
    <React.StrictMode>
      <CustomThemeProvider>
        <SnackbarProvider
          anchorOrigin={{
            vertical: "top",
            horizontal: "right",
          }}
          variant="error"
        >
          <CssBaseline />
          <App />
        </SnackbarProvider>
      </CustomThemeProvider>
    </React.StrictMode>,
  );

// Render once the active language's translations are loaded and this launch's
// API secret cookie is set, so nothing (including <img> tags pointing at the
// API) calls the backend without it. Either may fail (e.g. the backend is not
// reachable yet): render anyway, the app already reports backend errors.
Promise.allSettled([i18nReady, startLaunchSession()]).then(renderApp);
