import React from "react";
import {
  NavbarSecondaryMenuFiller,
  ThemeClassNames,
} from "@docusaurus/theme-common";
import { useNavbarMobileSidebar } from "@docusaurus/theme-common/internal";
import DocSidebarItems from "@theme/DocSidebarItems";
import SidebarFilter from "@site/src/components/sidebar/SidebarFilter";
import {
  useHasSidebarFilter,
  useSidebarFilter,
} from "@site/src/components/sidebar/useSidebarFilter";

function SecondaryMenu({ sidebar, path, hasFilter }) {
  const mobileSidebar = useNavbarMobileSidebar();
  const { text, setText, query, items } = useSidebarFilter(sidebar);

  return (
    <>
      {hasFilter && (
        <SidebarFilter
          text={text}
          onChange={setText}
          isEmpty={items.length === 0}
        />
      )}
      <ul className={`${ThemeClassNames.docs.docSidebarMenu} menu__list`}>
        <DocSidebarItems
          key={query}
          items={items}
          activePath={path}
          level={1}
          onItemClick={(item) => {
            // A group without its own page only opens and closes.
            if (item.type === "link" || item.href) {
              mobileSidebar.toggle();
            }
          }}
        />
      </ul>
    </>
  );
}

function DocSidebarMobile(props) {
  // The menu is drawn in the navbar, outside the provider of the sidebar.
  const hasFilter = useHasSidebarFilter();

  return (
    <NavbarSecondaryMenuFiller
      component={SecondaryMenu}
      props={{ ...props, hasFilter }}
    />
  );
}

export default React.memo(DocSidebarMobile);
