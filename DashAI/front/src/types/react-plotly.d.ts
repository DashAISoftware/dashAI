declare module "react-plotly.js" {
  import type { ComponentClass } from "react";

  const Plot: ComponentClass<Record<string, unknown>>;
  export default Plot;
}
