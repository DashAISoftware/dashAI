import { useRef, type KeyboardEvent } from "react";

interface RovingOptions {
  count: number;
  activeIndex: number;
  onSelect: (index: number) => void;
  isDisabled?: (index: number) => boolean;
  verticalArrows?: boolean;
}

export default function useRovingTabIndex({
  count,
  activeIndex,
  onSelect,
  isDisabled = () => false,
  verticalArrows = false,
}: RovingOptions) {
  const itemsRef = useRef<(HTMLElement | null)[]>([]);
  const enabled = Array.from({ length: count }, (_, index) => index).filter(
    (index) => !isDisabled(index),
  );
  const tabStop =
    activeIndex >= 0 && activeIndex < count && !isDisabled(activeIndex)
      ? activeIndex
      : (enabled[0] ?? -1);

  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (enabled.length === 0) return;
    const current = Math.max(enabled.indexOf(tabStop), 0);
    const forward =
      event.key === "ArrowRight" ||
      (verticalArrows && event.key === "ArrowDown");
    const backward =
      event.key === "ArrowLeft" || (verticalArrows && event.key === "ArrowUp");
    let next: number;
    if (forward) next = (current + 1) % enabled.length;
    else if (backward) next = (current - 1 + enabled.length) % enabled.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = enabled.length - 1;
    else return;
    event.preventDefault();
    const target = enabled[next];
    itemsRef.current[target]?.focus();
    if (target !== activeIndex) onSelect(target);
  };

  return (index: number) => ({
    ref: (node: HTMLElement | null) => {
      itemsRef.current[index] = node;
    },
    tabIndex: index === tabStop ? 0 : -1,
    onKeyDown,
  });
}
