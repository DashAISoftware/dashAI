import {
  forwardRef,
  lazy,
  Suspense,
  useState,
  type CSSProperties,
  type Ref,
} from "react";

interface LazyPlotProps {
  style?: CSSProperties;
  className?: string;
  [key: string]: unknown;
}

type PlotModule = typeof import("react-plotly.js");

let plotModule: PlotModule | null = null;
let plotPromise: Promise<PlotModule> | null = null;

const loadPlot = () => {
  plotPromise ??= import("react-plotly.js").then((module) => {
    plotModule = module;
    return module;
  });
  return plotPromise;
};

const Plot = lazy(loadPlot);

export function schedulePlotPreload() {
  if (plotPromise) return undefined;
  let idle = 0;
  let timer = 0;
  const frame = window.requestAnimationFrame(() => {
    if (typeof window.requestIdleCallback === "function") {
      idle = window.requestIdleCallback(() => void loadPlot(), {
        timeout: 3000,
      });
    } else {
      timer = window.setTimeout(() => void loadPlot(), 1500);
    }
  });
  return () => {
    window.cancelAnimationFrame(frame);
    if (idle) window.cancelIdleCallback(idle);
    if (timer) window.clearTimeout(timer);
  };
}

const LazyPlot = forwardRef(function LazyPlot(
  props: LazyPlotProps,
  ref: Ref<InstanceType<PlotModule["default"]>>,
) {
  const [LoadedPlot] = useState(() => plotModule?.default ?? null);
  if (LoadedPlot) return <LoadedPlot ref={ref} {...props} />;
  return (
    <Suspense
      fallback={<div style={props.style} className={props.className} />}
    >
      <Plot ref={ref} {...props} />
    </Suspense>
  );
});

export default LazyPlot;
