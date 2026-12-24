import React from "react";
import { translate } from "@docusaurus/Translate";
import { useNavbarMobileSidebar } from "@docusaurus/theme-common/internal";
import NavbarLogo from "@theme/Navbar/Logo";

// Without the color mode button of the original, which is now a row of the menu.
export default function NavbarMobileSidebarHeader() {
  const mobileSidebar = useNavbarMobileSidebar();

  return (
    <div className="navbar-sidebar__brand">
      <NavbarLogo />
      <button
        type="button"
        className="clean-btn navbar-sidebar__close"
        aria-label={translate({
          id: "theme.docs.sidebar.closeSidebarButtonAriaLabel",
          message: "Close navigation bar",
        })}
        onClick={() => mobileSidebar.toggle()}
      >
        <svg
          width="22"
          height="22"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          aria-hidden="true"
        >
          <path d="M6 6l12 12M18 6L6 18" />
        </svg>
      </button>
    </div>
  );
}
