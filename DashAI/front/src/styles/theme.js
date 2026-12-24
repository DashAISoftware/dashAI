import { dialogElevation, floatingPanelSx } from "./surfaces";

const MONO = '"Geist Mono", monospace';

const TEXT_VARIANTS = [
  "h1",
  "h2",
  "h5",
  "h6",
  "subtitle1",
  "subtitle2",
  "body1",
  "body2",
  "caption",
  "code",
  "sectionLabel",
];

const getTheme = (mode) => ({
  spacing: 4,

  layout: {
    spacing: {
      xs: 1, //  4px — icon gaps, chip padding, tight inline elements
      sm: 2, //  8px — between items in the same group, form field rows
      md: 3, // 12px — compact section spacing, between related controls
      lg: 4, // 16px — card padding, internal section spacing
      xl: 6, // 24px — between distinct sections within a page
      xxl: 8, // 32px — between major content blocks, dialog padding
      xxxl: 12, // 48px — wide page-level spacing
      max: 16, // 64px — hero / full-page sections
    },
    dimensions: {
      railWidth: 76,
    },
    radius: {
      control: 8,
      surface: 10,
      sheet: 14,
      dialog: 16,
      pill: 999,
    },
    motion: {
      fast: "120ms",
      base: "180ms",
      slow: "260ms",
      easing: "cubic-bezier(0.2, 0, 0, 1)",
    },
    dash: {
      slope: "-6deg",
    },
  },

  palette: {
    mode,

    primary: {
      light: "#A7C7FF",
      main: "#2C7AFF",
      dark: "#001C34",
      contrastText: "#FEFEFF",
    },

    secondary: {
      light: "#5B96D6",
      main: "#1A5FA3",
      dark: "#001C34",
      contrastText: "#FEFEFF",
    },

    divider: mode === "dark" ? "rgba(254,254,255,0.10)" : "rgba(0,28,52,0.10)",

    background:
      mode === "dark"
        ? {
            default: "#191817",
            paper: "#1F1E1D",
            box: "#1B1A19",
          }
        : {
            default: "#FEFEFF",
            paper: "#FFFFFF",
            box: "#F5F8FF",
          },

    text:
      mode === "dark"
        ? {
            primary: "#fefeff",
            secondary: "rgba(254,254,255,0.76)",
            disabled: "rgba(254,254,255,0.40)",
          }
        : {
            primary: "#191817",
            secondary: "rgba(25,24,23,0.72)",
            disabled: "rgba(25,24,23,0.35)",
          },

    action:
      mode === "dark"
        ? {
            hover: "rgba(44,122,255,0.06)",
            selected: "rgba(44,122,255,0.10)",
            disabled: "rgba(254,254,255,0.30)",
            disabledBackground: "rgba(254,254,255,0.12)",
          }
        : {
            hover: "rgba(44,122,255,0.06)",
            selected: "rgba(44,122,255,0.10)",
            disabled: "rgba(0,0,0,0.26)",
            disabledBackground: "rgba(0,0,0,0.12)",
          },

    error: {
      main: mode === "dark" ? "#ff8383" : "#d32f2f",
    },
    warning: {
      main: mode === "dark" ? "#fbc02d" : "#f9a825",
    },
    cancelled: {
      main: "#FFA578",
      light: "#FFA578",
      dark: "#79310C",
      contrastText: "#79310C",
      text: mode === "dark" ? "#FFA578" : "#79310C",
    },
    success: {
      main: "#43A047",
      light: "#4caf50",
    },
    info: {
      main: "#2C7AFF",
      light: "#A7C7FF",
    },

    // Placeholder highlight for prompt templates (chunks, input, etc.)
    placeholder:
      mode === "dark"
        ? {
            bg: "rgba(255, 183, 77, 0.15)",
            text: "#FFB74D",
            border: "rgba(255, 183, 77, 0.30)",
          }
        : {
            bg: "rgba(249, 168, 37, 0.12)",
            text: "#E65100",
            border: "rgba(230, 81, 0, 0.25)",
          },

    // Module accent colors — dark uses lighter variants, light uses darker variants
    accent: {
      // Datasets → orange-brown
      brown: mode === "dark" ? "#FFA578" : "#79310C",
      brownDim:
        mode === "dark" ? "rgba(255,165,120,0.12)" : "rgba(121,49,12,0.12)",
      brownBorder:
        mode === "dark" ? "rgba(255,165,120,0.22)" : "rgba(121,49,12,0.22)",
      brownGlow:
        mode === "dark" ? "rgba(255,165,120,0.04)" : "rgba(121,49,12,0.04)",
      // Models → blue
      blue: mode === "dark" ? "#A7C7FF" : "#2C7AFF",
      blueDim:
        mode === "dark" ? "rgba(167,199,255,0.12)" : "rgba(44,122,255,0.12)",
      blueBorder:
        mode === "dark" ? "rgba(167,199,255,0.22)" : "rgba(44,122,255,0.22)",
      blueGlow:
        mode === "dark" ? "rgba(167,199,255,0.04)" : "rgba(44,122,255,0.04)",
      // Generative → teal/mint
      teal: mode === "dark" ? "#90F1C4" : "#005967",
      tealDim:
        mode === "dark" ? "rgba(144,241,196,0.12)" : "rgba(0,89,103,0.12)",
      tealBorder:
        mode === "dark" ? "rgba(144,241,196,0.22)" : "rgba(0,89,103,0.22)",
      tealGlow:
        mode === "dark" ? "rgba(144,241,196,0.04)" : "rgba(0,89,103,0.04)",
      // Plugins → purple
      purple: mode === "dark" ? "#FEE8FF" : "#A54DA9",
      purpleDim:
        mode === "dark" ? "rgba(254,232,255,0.12)" : "rgba(165,77,169,0.12)",
      purpleBorder:
        mode === "dark" ? "rgba(254,232,255,0.22)" : "rgba(165,77,169,0.22)",
      purpleGlow:
        mode === "dark" ? "rgba(254,232,255,0.04)" : "rgba(165,77,169,0.04)",
    },

    accentInverse: {
      brown: mode === "dark" ? "#79310C" : "#FFA578",
      brownDim: mode === "dark" ? "#79310C1F" : "#FFA5781F",
      blue: mode === "dark" ? "#2C7AFF" : "#A7C7FF",
      blueDim: mode === "dark" ? "#2C7AFF1F" : "#A7C7FF1F",
      teal: mode === "dark" ? "#005967" : "#90F1C4",
      tealDim: mode === "dark" ? "#0059671F" : "#90F1C41F",
      purple: mode === "dark" ? "#A54DA9" : "#FEE8FF",
      purpleDim: mode === "dark" ? "#A54DA91F" : "#FEE8FF1F",
    },

    status: {
      notStarted: mode === "dark" ? "#626262" : "#9e9e9e",
      started: "#2C7AFF",
      finished: "#43A047",
      delivered: "#2C7AFF",
      error: mode === "dark" ? "#A70909" : "#c62828",
      cancelled: "#FFA578",
    },

    dataType: {
      numerical: "#00BEBB",
      integer: "#5c6bc0",
      categorical: "#9c27b0",
      text: "#d4a054",
      boolean: "#8bc34a",
      datetime: "#e91e63",
      image: "#6E86E8",
      default: "#757575",
    },

    dataTypeText:
      mode === "dark"
        ? {
            numerical: "#00BEBB",
            integer: "#7e90e8",
            categorical: "#d867ed",
            text: "#d4a054",
            boolean: "#8bc34a",
            datetime: "#ff5c82",
            image: "#7790f3",
            default: "#969696",
          }
        : {
            numerical: "#037472",
            integer: "#5361b5",
            categorical: "#9c27b0",
            text: "#8e5e00",
            boolean: "#497301",
            datetime: "#cd0053",
            image: "#4c60be",
            default: "#676767",
          },

    chart: {
      train: "#66bb6a",
      test: "#42a5f5",
      validation: "#ff9800",
      palette: [
        "#66bb6a",
        "#42a5f5",
        "#ff9800",
        "#ab47bc",
        "#ef5350",
        "#26a69a",
        "#8d6e63",
        "#78909c",
      ],
    },

    ui:
      mode === "dark"
        ? {
            border: "rgba(254,254,255,0.10)",
            borderLight: "rgba(254,254,255,0.06)",
            borderMed: "rgba(254,254,255,0.16)",
            borderDark: "rgba(254,254,255,0.22)",
            panelDark: "#1B1A19",
            panelMedium: "#1F1E1D",
            panelLight: "#232221",
            scrollbar: "rgba(254,254,255,0.20)",
            scrollbarHover: "rgba(254,254,255,0.35)",
            hover: "rgba(254,254,255,0.04)",
            divider: "rgba(254,254,255,0.10)",
            box: "#1B1A19",
            disabled: "#232221",
            rowDisabled: "rgba(255,255,255,0.04)",
          }
        : {
            border: "rgba(0,28,52,0.10)",
            borderLight: "rgba(0,28,52,0.06)",
            borderMed: "rgba(0,28,52,0.16)",
            borderDark: "rgba(0,28,52,0.22)",
            panelDark: "#EEF2FF",
            panelMedium: "#F5F8FF",
            panelLight: "#FFFFFF",
            scrollbar: "#A7C7FF",
            scrollbarHover: "#7AABFF",
            hover: "rgba(44,122,255,0.04)",
            divider: "rgba(0,28,52,0.10)",
            box: "#F5F8FF",
            disabled: "#EEF2FF",
            rowDisabled: "rgba(44,122,255,0.04)",
          },
  },

  typography: {
    fontFamily: '"Geist", sans-serif',
    fontFamilyMono: MONO,

    h1: {
      fontSize: "24px",
      fontWeight: 700,
      letterSpacing: "-0.01em",
      lineHeight: 1.3,
    },
    h2: {
      fontSize: "20px",
      fontWeight: 700,
      letterSpacing: "-0.01em",
      lineHeight: 1.3,
    },
    h5: { fontSize: "16px", fontWeight: 700, lineHeight: 1.4 },
    h6: { fontSize: "16px", fontWeight: 600 },

    subtitle1: { fontSize: "14px", fontWeight: 400, lineHeight: 1.6 },
    subtitle2: { fontSize: "13px", fontWeight: 400, lineHeight: 1.6 },
    body1: { fontSize: "16px", fontWeight: 400, lineHeight: 1.6 },
    body2: { fontSize: "12px", fontWeight: 400, lineHeight: 1.5 },
    caption: { fontSize: "12px", fontWeight: 400 },
    code: {
      fontFamily: MONO,
      fontSize: "12px",
      fontWeight: 400,
    },

    sectionLabel: {
      fontFamily: MONO,
      fontSize: "9px",
      fontWeight: 500,
      letterSpacing: "0.2em",
      textTransform: "uppercase",
    },
    button: {
      fontSize: "16px",
      fontWeight: 500,
      letterSpacing: "-0.01em",
      textTransform: "none",
    },
  },

  components: {
    MuiTypography: {
      defaultProps: {
        variantMapping: { subtitle1: "p", subtitle2: "p" },
      },
    },
    MuiButtonBase: {
      styleOverrides: {
        root: {
          fontFamily: "inherit",
        },
      },
    },
    MuiDialog: {
      styleOverrides: {
        paper: ({ theme }) => ({
          backgroundImage: "none",
          boxShadow: dialogElevation(theme),
        }),
      },
    },
    MuiMenu: {
      styleOverrides: {
        paper: ({ theme }) => floatingPanelSx(theme),
      },
    },
    MuiIconButton: {
      styleOverrides: {
        colorPrimary: ({ theme }) => ({
          "&:hover": {
            backgroundColor: `${theme.palette.secondary.main}1A`,
          },
        }),
      },
    },
    MuiButton: {
      styleOverrides: {
        containedPrimary: ({ theme }) => ({
          "&:hover": {
            backgroundColor: theme.palette.secondary.main,
          },
        }),
      },
    },
    MuiTableCell: {
      styleOverrides: {
        head: {
          textAlign: "center",
        },
      },
    },
    MuiAlert: {
      styleOverrides: {
        standardWarning: ({ theme }) =>
          theme.palette.mode === "light"
            ? {
                backgroundColor: `${theme.palette.warning.main}35`,
                border: `1px solid ${theme.palette.warning.main}70`,
              }
            : {},
      },
    },
    MuiCssBaseline: {
      styleOverrides: (theme) => `
        :root {
          --dash-font-mono: ${theme.typography.fontFamilyMono};
          ${TEXT_VARIANTS.map(
            (variant) =>
              `--dash-text-${variant}: ${theme.typography[variant].fontSize};`,
          ).join("\n")}
        }
        ::-webkit-scrollbar { width: 10px; height: 10px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-corner { background: transparent; }
        ::-webkit-scrollbar-button { display: none; width: 0; height: 0; }
        ::-webkit-scrollbar-thumb {
          border-radius: 999px;
          border: 2.5px solid transparent;
          background-clip: padding-box;
          background-color: ${
            mode === "dark" ? "rgba(254,254,255,0.22)" : "rgba(0,28,52,0.22)"
          };
          min-height: 32px;
          min-width: 32px;
        }
        ::-webkit-scrollbar-thumb:hover {
          border-width: 1.5px;
          background-color: ${
            mode === "dark" ? "rgba(167,199,255,0.62)" : "rgba(44,122,255,0.62)"
          };
        }
        ::-webkit-scrollbar-thumb:active {
          border-width: 1.5px;
          background-color: ${mode === "dark" ? "#A7C7FF" : "#2C7AFF"};
        }
        @supports not selector(::-webkit-scrollbar) {
          * {
            scrollbar-width: thin;
            scrollbar-color: ${
              mode === "dark"
                ? "rgba(254,254,255,0.28) transparent"
                : "rgba(0,28,52,0.28) transparent"
            };
          }
        }
        @keyframes dashRise {
          from { opacity: 0; transform: translateY(8px); }
          to { opacity: 1; transform: translateY(0); }
        }
        @media (prefers-reduced-motion: reduce) {
          *, *::before, *::after {
            animation-duration: 1ms !important;
            transition-duration: 1ms !important;
          }
        }
      `,
    },
  },
});

export default getTheme;
