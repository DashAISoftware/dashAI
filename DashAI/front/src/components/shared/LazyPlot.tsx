import {
  forwardRef,
  lazy,
  Suspense,
  useEffect,
  useState,
  type CSSProperties,
  type Ref,
} from "react";
import { Box, CircularProgress } from "@mui/material";

interface LazyPlotProps {
  style?: CSSProperties;
  className?: string;
  layout?: { height?: number | string };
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

export function usePlotReady(enabled = true) {
  const [ready, setReady] = useState(() => plotModule !== null);
  useEffect(() => {
    if (ready || !enabled) return undefined;
    let active = true;
    const done = () => {
      if (active) setReady(true);
    };
    loadPlot().then(done, done);
    return () => {
      active = false;
    };
  }, [ready, enabled]);
  return ready;
}

export function hasPlotlyArtifact(items: unknown): boolean {
  if (Array.isArray(items)) return items.some(hasPlotlyArtifact);
  if (!items || typeof items !== "object") return false;
  const item = items as {
    type?: unknown;
    groups?: unknown;
    artifacts?: unknown;
  };
  return (
    item.type === "plotly" ||
    hasPlotlyArtifact(item.groups) ||
    hasPlotlyArtifact(item.artifacts)
  );
}

function PlotPending({ style, className, layout }: LazyPlotProps) {
  return (
    <Box
      style={style}
      className={className}
      sx={{
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        minHeight: layout?.height ?? style?.height,
      }}
    >
      <CircularProgress />
    </Box>
  );
}

const LazyPlot = forwardRef(function LazyPlot(
  props: LazyPlotProps,
  ref: Ref<InstanceType<PlotModule["default"]>>,
) {
  const [LoadedPlot] = useState(() => plotModule?.default ?? null);
  if (LoadedPlot) return <LoadedPlot ref={ref} {...props} />;
  return (
    <Suspense
      fallback={
        <PlotPending
          style={props.style}
          className={props.className}
          layout={props.layout}
        />
      }
    >
      <Plot ref={ref} {...props} />
    </Suspense>
  );
});

export default LazyPlot;
