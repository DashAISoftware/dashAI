import React from "react";
import ReactDOM from "react-dom/client";
import "./styles/geist-font.css";
import "./index.css";
import CssBaseline from "@mui/material/CssBaseline";
import App from "./App";
import { SnackbarProvider } from "notistack";
import { CustomThemeProvider } from "./contexts/ThemeContext";
import { SNACKBAR_COMPONENTS } from "./components/notifications/AppSnackbar";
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
          autoHideDuration={null}
          maxSnack={4}
          preventDuplicate
          Components={SNACKBAR_COMPONENTS}
          classes={{ containerAnchorOriginTopRight: "app-snackbar-stack" }}
        >
          <CssBaseline />
          <App />
        </SnackbarProvider>
      </CustomThemeProvider>
    </React.StrictMode>,
  );

Promise.allSettled([i18nReady, startLaunchSession()]).then(renderApp);
