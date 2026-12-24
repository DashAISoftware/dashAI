import React from "react";
import Link from "@docusaurus/Link";
import Translate from "@docusaurus/Translate";
import { useThemeConfig } from "@docusaurus/theme-common";
import { useNavbarMobileSidebar } from "@docusaurus/theme-common/internal";
import NavbarItem from "@theme/NavbarItem";
import LogoLine from "@site/src/components/logo/LogoLine";
import MobileMenuSettings from "@site/src/components/navbar/MobileMenuSettings";
import sectionDescriptions from "@site/src/components/sectionDescriptions";

function ItemText({ title, desc }) {
  return (
    <span>
      <span className="mobile-menu__title">{title}</span>
      <span className="mobile-menu__desc">{desc}</span>
    </span>
  );
}

// Same groups and look as the mobile menu of www.dash-ai.com.
export default function NavbarMobilePrimaryMenu() {
  const mobileSidebar = useNavbarMobileSidebar();
  const sections = useThemeConfig().navbar.items.filter(
    (item) => item.type === "docSidebar",
  );

  return (
    <div className="mobile-menu">
      <section className="mobile-menu__group">
        <h2>
          <Translate id="home.title">Documentation</Translate>
        </h2>
        <ul className="menu__list">
          {sections.map((item) => (
            <NavbarItem
              mobile
              {...item}
              key={item.sidebarId}
              className="mobile-menu__item"
              label={
                <>
                  <LogoLine />
                  <ItemText
                    title={item.label}
                    desc={sectionDescriptions[item.sidebarId]}
                  />
                </>
              }
              onClick={() => mobileSidebar.toggle()}
            />
          ))}
        </ul>
      </section>
      <section className="mobile-menu__group">
        <h2>
          <Translate id="mobileMenu.resources">Resources</Translate>
        </h2>
        <Link
          className="mobile-menu__item"
          to="https://www.dash-ai.com/download"
        >
          <ItemText
            title={
              <Translate id="mobileMenu.downloads.title">Downloads</Translate>
            }
            desc={
              <Translate id="mobileMenu.downloads.desc">
                Installers for Windows, macOS and Linux.
              </Translate>
            }
          />
        </Link>
        <Link
          className="mobile-menu__item"
          to="https://github.com/DashAISoftware/DashAI"
        >
          <span className="mobile-menu__title">
            <Translate id="mobileMenu.github">GitHub repository</Translate>
          </span>
        </Link>
      </section>
      <MobileMenuSettings />
    </div>
  );
}
