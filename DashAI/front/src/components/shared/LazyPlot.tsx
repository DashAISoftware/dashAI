import {
  forwardRef,
  lazy,
  Suspense,
  type CSSProperties,
  type Ref,
} from "react";

interface LazyPlotProps {
  style?: CSSProperties;
  className?: string;
  [key: string]: unknown;
}

const Plot = lazy(() => import("react-plotly.js"));

const LazyPlot = forwardRef(function LazyPlot(
  props: LazyPlotProps,
  ref: Ref<InstanceType<typeof import("react-plotly.js").default>>,
) {
  return (
    <Suspense
      fallback={<div style={props.style} className={props.className} />}
    >
      <Plot ref={ref} {...props} />
    </Suspense>
  );
});

export default LazyPlot;
