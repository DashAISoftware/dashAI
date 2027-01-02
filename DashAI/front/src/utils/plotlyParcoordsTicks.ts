const TICK_SIZE = 12;
const TICK_WEIGHT = 600;
const OUTLINE = [
  [2, 0],
  [-2, 0],
  [0, 2],
  [0, -2],
  [1.5, 1.5],
  [1.5, -1.5],
  [-1.5, 1.5],
  [-1.5, -1.5],
];

export default function withClearParcoordsTicks<T>(
  data: T,
  background: string,
): T {
  if (!Array.isArray(data)) return data;
  if (!data.some((trace) => trace?.type === "parcoords")) return data;
  const shadow = OUTLINE.map(
    ([x, y]) => `${x}px ${y}px 1px ${background}`,
  ).join(", ");
  return data.map((trace) =>
    trace?.type === "parcoords"
      ? {
          ...trace,
          tickfont: {
            size: TICK_SIZE,
            weight: TICK_WEIGHT,
            shadow,
            ...trace.tickfont,
          },
        }
      : trace,
  ) as T;
}
