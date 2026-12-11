import React, { createContext, useState, useMemo, useEffect } from "react";
import { ThemeProvider, createTheme } from "@mui/material/styles";
import { deDE, enUS, esES, ptBR, zhCN } from "@mui/material/locale";
import { useTranslation } from "react-i18next";
import getTheme from "../styles/theme";
import { safeLocalStorage } from "../utils/storage";

export const ColorModeContext = createContext({ toggleColorMode: () => {} });

const MUI_LOCALES = {
  en: enUS,
  es: {
    components: {
      ...esES.components,
      MuiAutocomplete: {
        defaultProps: {
          ...esES.components.MuiAutocomplete.defaultProps,
          openText: "Abrir",
        },
      },
    },
  },
  pt: ptBR,
  de: deDE,
  zh: zhCN,
};

export function CustomThemeProvider({ children }) {
  const { i18n, t } = useTranslation(["common"]);
  const language = (i18n.language || "en").split("-")[0];
  const [mode, setMode] = useState(() => {
    // Load saved theme from localStorage or default to dark
    const savedMode = safeLocalStorage.getItem("themeMode");
    return savedMode || "dark";
  });

  // Save theme preference to localStorage whenever it changes
  useEffect(() => {
    safeLocalStorage.setItem("themeMode", mode);
  }, [mode]);

  const colorMode = useMemo(
    () => ({
      toggleColorMode: () => {
        setMode((prevMode) => (prevMode === "light" ? "dark" : "light"));
      },
    }),
    [],
  );

  const theme = useMemo(
    () =>
      createTheme(getTheme(mode), MUI_LOCALES[language] ?? enUS, {
        components: {
          MuiAutocomplete: {
            defaultProps: { loadingText: t("common:loading") },
          },
          MuiTablePagination: {
            defaultProps: {
              labelDisplayedRows: ({ from, to, count }) =>
                count === -1
                  ? t("common:paginationRangeMore", { from, to })
                  : t("common:paginationRange", { from, to, total: count }),
            },
          },
          MuiPagination: {
            defaultProps: {
              "aria-label": t("common:pagination.navigation"),
              getItemAriaLabel: (type, page, selected) => {
                if (type === "page") {
                  return selected
                    ? t("common:pagination.page", { page })
                    : t("common:pagination.goToPage", { page });
                }
                if (type === "first") return t("common:pagination.first");
                if (type === "last") return t("common:pagination.last");
                if (type === "next") return t("common:pagination.next");
                return t("common:pagination.previous");
              },
            },
          },
        },
      }),
    [mode, language, t],
  );

  // Plotly.js hardcodes its updatemenus (dropdown selector) hover/active item
  // background to a near-white color with no layout option to override it -
  // see plotly.js/src/components/updatemenus/constants.js. Stamping the mode
  // here lets a plain CSS rule (index.css) neutralize it in dark mode only,
  // where it makes the selected item's text unreadable.
  useEffect(() => {
    document.documentElement.dataset.theme = mode;
    document.documentElement.style.setProperty(
      "--dashai-plot-menu-highlight",
      theme.palette.background.paper,
    );
  }, [mode, theme]);

  return (
    <ColorModeContext.Provider value={colorMode}>
      <ThemeProvider theme={theme}>{children}</ThemeProvider>
    </ColorModeContext.Provider>
  );
}
