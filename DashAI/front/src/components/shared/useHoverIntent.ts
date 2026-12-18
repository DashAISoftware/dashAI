import {
  useEffect,
  useMemo,
  useRef,
  type FocusEvent,
  type PointerEvent,
} from "react";

const pointer = { x: Number.NaN, y: Number.NaN, moved: false };
let trackers = 0;

function trackPointer(event: globalThis.PointerEvent) {
  pointer.moved = event.clientX !== pointer.x || event.clientY !== pointer.y;
  pointer.x = event.clientX;
  pointer.y = event.clientY;
}

export interface HoverIntent {
  close: () => void;
  dismiss: () => void;
  onPointerMove: (event: PointerEvent<HTMLElement>) => void;
  onPointerLeave: () => void;
  onFocus: (event: FocusEvent<HTMLElement>) => void;
  onBlur: () => void;
}

export default function useHoverIntent(
  onChange: (anchor: HTMLElement | null) => void,
): HoverIntent {
  const onChangeRef = useRef(onChange);

  useEffect(() => {
    onChangeRef.current = onChange;
  });

  const intent = useMemo<HoverIntent>(() => {
    let watched: HTMLElement | null = null;
    let opened = false;
    let dismissed = false;

    function stopWatching() {
      watched = null;
      document.removeEventListener("scroll", closeOnScroll, true);
    }

    function close() {
      stopWatching();
      if (!opened) return;
      opened = false;
      onChangeRef.current(null);
    }

    function closeOnScroll(event: Event) {
      if (
        watched &&
        event.target instanceof Node &&
        event.target.contains(watched)
      ) {
        close();
      }
    }

    function open(target: HTMLElement) {
      if (opened) return;
      opened = true;
      onChangeRef.current(target);
    }

    return {
      close,
      dismiss() {
        dismissed = true;
        close();
      },
      onPointerMove(event) {
        if (opened || dismissed || !pointer.moved) return;
        if (event.pointerType === "touch" || event.buttons !== 0) return;
        watched = event.currentTarget;
        document.addEventListener("scroll", closeOnScroll, true);
        open(event.currentTarget);
      },
      onPointerLeave() {
        dismissed = false;
        close();
      },
      onFocus(event) {
        if (
          event.target === event.currentTarget &&
          event.currentTarget.matches(":focus-visible")
        ) {
          stopWatching();
          open(event.currentTarget);
        }
      },
      onBlur: close,
    };
  }, []);

  useEffect(() => {
    trackers += 1;
    if (trackers === 1) {
      document.addEventListener("pointermove", trackPointer, true);
    }
    return () => {
      trackers -= 1;
      if (trackers === 0) {
        document.removeEventListener("pointermove", trackPointer, true);
      }
      intent.close();
    };
  }, [intent]);

  return intent;
}
