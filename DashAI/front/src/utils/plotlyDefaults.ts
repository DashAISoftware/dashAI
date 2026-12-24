import type { Theme } from "@mui/material/styles";
import { heatmapColorscale } from "../styles/heatmapDesign";

type Settings = Record<string, unknown>;
type Scale = [number, string][];

const SEQUENTIAL: Scale = [
  [0, "#A7C7FF"],
  [0.5, "#2C7AFF"],
  [1, "#001C34"],
];
const SURFACE: Scale = [
  [0, "#FFFFFF"],
  [1, "#2C7AFF"],
];
const DIVERGING: Scale = [
  [0, "#E65100"],
  [0.5, "#FFFFFF"],
  [1, "#2C7AFF"],
];

const turned = (scale: Scale): Scale =>
  scale.map(([at, color]): [number, string] => [1 - at, color]).reverse();

const scaleKey = (scale: unknown) => JSON.stringify(scale).toUpperCase();

/**
 * The backend draws its charts in the colors of the light mode
 * (DashAI/back/core/chart_theme.py). For the dark mode, swap the ones that a
 * chart takes by default and leave the ones that somebody chose.
 */
export default function withDefaultColorsOf(
  theme: Theme,
  layout: Settings,
): Settings {
  const { palette } = theme;
  if (palette.mode !== "dark" || !layout) return layout;
  const sequential: Scale = [
    [0, palette.secondary.main],
    [0.5, palette.primary.main],
    [1, palette.primary.light],
  ];
  const scales = new Map<string, unknown>([
    [scaleKey(SEQUENTIAL), sequential],
    [scaleKey(turned(SEQUENTIAL)), turned(sequential)],
    [scaleKey(SURFACE), heatmapColorscale(theme, "sequential")],
    [scaleKey(DIVERGING), heatmapColorscale(theme, "diverging")],
  ]);
  const colors: Record<string, string> = {
    "#FFFFFF": palette.background.paper,
    "#191817": palette.text.primary,
    "rgba(0,28,52,0.10)": palette.divider,
  };
  const swapped = (value: unknown): unknown => {
    if (typeof value === "string") return colors[value] ?? value;
    if (Array.isArray(value)) {
      return scales.get(scaleKey(value)) ?? value.map(swapped);
    }
    if (value && typeof value === "object") {
      return Object.fromEntries(
        Object.entries(value).map(([key, item]) => [key, swapped(item)]),
      );
    }
    return value;
  };
  const next: Settings = { ...layout };
  if (layout.template) next.template = swapped(layout.template);
  Object.keys(layout)
    .filter((key) => /^coloraxis\d*$/.test(key))
    .forEach((key) => {
      const axis = layout[key] as Settings;
      const scale = scales.get(scaleKey(axis?.colorscale ?? null));
      if (scale) next[key] = { ...axis, colorscale: scale };
    });
  return next;
}
