import { useMemo, useState } from "react";
import { useDocsSidebar } from "@docusaurus/plugin-content-docs/client";

// Only the components have enough pages to need a filter.
const FILTERED_SIDEBAR = "componentsSidebar";

/** Lower case and without accents, to compare what the user types. */
function normalize(text) {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

/** Keep the pages that match, inside their open groups. */
export function filterItems(items, query) {
  return items.flatMap((item) => {
    const matches = normalize(item.label ?? "").includes(query);
    if (item.type !== "category") {
      return matches ? [item] : [];
    }
    // The name of a group brings all its pages.
    const children = matches ? item.items : filterItems(item.items, query);
    return children.length > 0
      ? [{ ...item, items: children, collapsed: false }]
      : [];
  });
}

export function useHasSidebarFilter() {
  return useDocsSidebar()?.name === FILTERED_SIDEBAR;
}

export function useSidebarFilter(sidebar) {
  const [text, setText] = useState("");
  const query = normalize(text);
  const items = useMemo(
    () => (query ? filterItems(sidebar, query) : sidebar),
    [sidebar, query],
  );
  return { text, setText, query, items };
}
