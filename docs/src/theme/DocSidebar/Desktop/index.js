import React, { useEffect, useRef } from "react";
import { useThemeConfig } from "@docusaurus/theme-common";
import Content from "@theme/DocSidebar/Desktop/Content";
import SidebarFilter from "@site/src/components/sidebar/SidebarFilter";
import {
  useHasSidebarFilter,
  useSidebarFilter,
} from "@site/src/components/sidebar/useSidebarFilter";

function HamburgerIcon() {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <line x1="3" y1="6" x2="21" y2="6" />
      <line x1="3" y1="12" x2="21" y2="12" />
      <line x1="3" y1="18" x2="21" y2="18" />
    </svg>
  );
}

// Space left above the current item after scrolling to it, in pixels.
const SCROLL_MARGIN = 48;

/** Scroll the menu to the current page, only when its item is out of view. */
function scrollToCurrentItem(container, smooth) {
  const menu = container?.querySelector(".menu");
  const item = menu?.querySelector('.menu__link[aria-current="page"]');
  if (!item) {
    return;
  }

  const menuRect = menu.getBoundingClientRect();
  const itemRect = item.getBoundingClientRect();
  if (itemRect.top >= menuRect.top && itemRect.bottom <= menuRect.bottom) {
    return;
  }

  const reducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  ).matches;
  menu.scrollTo({
    top: menu.scrollTop + itemRect.top - menuRect.top - SCROLL_MARGIN,
    behavior: smooth && !reducedMotion ? "smooth" : "auto",
  });
}

export default function DocSidebarDesktop({
  path,
  sidebar,
  onCollapse,
  isHidden,
}) {
  const {
    docs: {
      sidebar: { hideable },
    },
  } = useThemeConfig();

  const containerRef = useRef(null);
  const wasVisible = useRef(false);
  const hasFilter = useHasSidebarFilter();
  const { text, setText, query, items } = useSidebarFilter(sidebar);

  useEffect(() => {
    // No animation on the first load or when the sidebar is shown again.
    scrollToCurrentItem(containerRef.current, wasVisible.current);
    wasVisible.current = !isHidden;
  }, [path, isHidden]);

  useEffect(() => {
    // The full list is back: show the current page again.
    if (!query) {
      scrollToCurrentItem(containerRef.current, false);
    }
  }, [query]);

  if (isHidden) {
    return null;
  }

  return (
    <div ref={containerRef} className="dashai-sidebar-desktop">
      {/* Navbar-height header row - matches the top bar visually */}
      {hideable && (
        <div className="dashai-sidebar-header-row">
          <button
            type="button"
            className="dashai-sidebar-toggle-btn"
            onClick={onCollapse}
            title="Collapse sidebar"
            aria-label="Collapse sidebar"
          >
            <HamburgerIcon />
          </button>
        </div>
      )}
      {hasFilter && (
        <SidebarFilter
          text={text}
          onChange={setText}
          isEmpty={items.length === 0}
        />
      )}
      {/* The key opens the groups with results and goes back to the top */}
      <Content key={query} path={path} sidebar={items} />
    </div>
  );
}
