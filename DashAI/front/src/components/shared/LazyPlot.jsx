import { Suspense, forwardRef, lazy } from "react";

const Plot = lazy(() => import("react-plotly.js"));

const LazyPlot = forwardRef(function LazyPlot(props, ref) {
  return (
    <Suspense
      fallback={<div className={props.className} style={props.style} />}
    >
      <Plot ref={ref} {...props} />
    </Suspense>
  );
});

export default LazyPlot;
