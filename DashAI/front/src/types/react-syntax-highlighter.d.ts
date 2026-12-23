declare module "react-syntax-highlighter" {
  import type { ComponentType, CSSProperties, ReactNode } from "react";

  export const Prism: ComponentType<{
    language?: string;
    style?: Record<string, CSSProperties>;
    customStyle?: CSSProperties;
    PreTag?: string;
    children?: ReactNode;
  }>;
}

declare module "react-syntax-highlighter/dist/esm/styles/prism" {
  import type { CSSProperties } from "react";

  export const oneDark: Record<string, CSSProperties>;
  export const oneLight: Record<string, CSSProperties>;
}
