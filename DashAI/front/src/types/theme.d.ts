import "@mui/material/styles";
import "@mui/material/Typography";
import type { CSSProperties } from "react";

interface DashLayout {
  spacing: Record<string, number>;
  dimensions: Record<string, string | number>;
  radius: {
    control: number;
    surface: number;
    sheet: number;
    dialog: number;
    pill: number;
  };
  motion: {
    fast: string;
    base: string;
    slow: string;
    easing: string;
  };
  dash: {
    slope: string;
  };
}

declare module "@mui/material/styles" {
  interface Theme {
    layout: DashLayout;
  }
  interface ThemeOptions {
    layout?: Partial<DashLayout>;
  }
  interface Palette {
    cancelled: PaletteColor & { text: string };
    ui: Record<string, string>;
    accent: Record<string, string>;
    accentInverse: Record<string, string>;
    placeholder: Record<string, string>;
    chart: {
      train: string;
      test: string;
      validation: string;
      palette: string[];
    };
    dataType: Record<string, string>;
  }
  interface PaletteOptions {
    cancelled?: PaletteColorOptions & { text?: string };
    ui?: Record<string, string>;
    accent?: Record<string, string>;
    accentInverse?: Record<string, string>;
    placeholder?: Record<string, string>;
    chart?: {
      train: string;
      test: string;
      validation: string;
      palette: string[];
    };
    dataType?: Record<string, string>;
  }
  interface TypeBackground {
    box: string;
  }
  interface TypographyVariants {
    sectionLabel: CSSProperties;
    navItem: CSSProperties;
    tabLabel: CSSProperties;
    statusBadge: CSSProperties;
    code: CSSProperties;
  }
  interface TypographyVariantsOptions {
    sectionLabel?: CSSProperties;
    navItem?: CSSProperties;
    tabLabel?: CSSProperties;
    statusBadge?: CSSProperties;
    code?: CSSProperties;
  }
}

declare module "@mui/material/Typography" {
  interface TypographyPropsVariantOverrides {
    sectionLabel: true;
    navItem: true;
    tabLabel: true;
    statusBadge: true;
    code: true;
  }
}
