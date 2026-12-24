interface Trace {
  marker?: unknown;
}

interface Figure {
  data?: Trace[];
  frames?: unknown[];
  layout?: { sliders?: object[] };
}

interface Menu {
  buttons?: { method?: string }[];
}

interface PlotElement extends HTMLElement {
  data?: Trace[];
  layout?: { updatemenus?: Menu[] };
  _transitionData?: { _frames?: unknown[] };
}

export const hasFrames = (figure?: Figure | null) =>
  Array.isArray(figure?.frames) && figure.frames.length > 0;

export function ownTraces<T extends Trace>(data: T[]): T[] {
  return data.map((trace) => ({
    ...trace,
    ...(trace.marker ? { marker: { ...trace.marker } } : {}),
  }));
}

export function ownSliders<T extends { sliders?: object[] }>(layout: T): T {
  if (!layout.sliders) return layout;
  return {
    ...layout,
    sliders: layout.sliders.map((slider) => ({ ...slider })),
  };
}

export function ownFigure<T extends Figure>(figure: T): T {
  if (!hasFrames(figure)) return figure;
  return {
    ...figure,
    data: ownTraces(figure.data ?? []),
    layout: ownSliders(figure.layout ?? {}),
  };
}

const playsFrames = (menu: Menu) =>
  (menu.buttons ?? []).some(({ method }) => method === "animate");

export function imageSource(element: PlotElement) {
  if (!element._transitionData?._frames?.length) return element;
  return {
    data: element.data,
    layout: {
      ...element.layout,
      updatemenus: (element.layout?.updatemenus ?? []).filter(
        (menu) => !playsFrames(menu),
      ),
    },
  };
}
