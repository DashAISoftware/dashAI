// @ts-check
const prismThemes = require("./src/prismThemes");
const darkImages = require("./src/remark/darkImages");

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: "dashAI Documentation",
  tagline: "Open-source ML platform for developers",
  favicon: "img/dashai-isotype.svg",

  url: "https://docs.dash-ai.com",
  baseUrl: "/",

  organizationName: "DashAISoftware",
  projectName: "DashAI",

  onBrokenLinks: "throw",
  onBrokenMarkdownLinks: "warn",

  i18n: {
    defaultLocale: "en",
    locales: ["en", "es"],
    localeConfigs: {
      en: { label: "English" },
      es: { label: "Español" },
    },
  },

  presets: [
    [
      "classic",
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          sidebarPath: require.resolve("./sidebars.js"),
          editUrl:
            "https://github.com/DashAISoftware/DashAI/tree/develop/docs/",
          routeBasePath: "/",
          beforeDefaultRemarkPlugins: [darkImages],
        },
        blog: false,
        theme: {
          customCss: [
            require.resolve("./src/css/custom.css"),
            require.resolve("./src/css/home.css"),
          ],
        },
      }),
    ],
  ],

  plugins: [
    [
      require.resolve("@easyops-cn/docusaurus-search-local"),
      {
        hashed: true,
        docsRouteBasePath: "/",
      },
    ],
    // Keeps the links to pages that were moved or merged working. Only the
    // production build creates these redirects.
    [
      "@docusaurus/plugin-client-redirects",
      {
        redirects: [
          {
            from: [
              "/discover/features",
              "/discover/use-cases",
              "/discover/workbench",
            ],
            to: "/discover/overview",
          },
          { from: "/deep-dive/comparison", to: "/discover/comparison" },
          {
            from: "/learn/guides/datasets",
            to: "/learn/tutorials/upload-dataset",
          },
          {
            from: ["/learn/guides/models", "/learn/tutorials/Models/overview"],
            to: "/learn/tutorials/Models/train",
          },
          {
            from: "/learn/guides/generative",
            to: "/learn/tutorials/generative",
          },
          { from: "/learn/guides/plugins", to: "/learn/tutorials/plugins" },
        ],
      },
    ],
  ],

  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      navbar: {
        title: "Docs",
        logo: {
          alt: "dashAI",
          src: "img/dashai-logo.svg",
          height: 20,
        },
        items: [
          {
            type: "docSidebar",
            sidebarId: "discoverSidebar",
            position: "left",
            label: "Introduction",
            className: "navbar-item--discover",
          },
          {
            type: "docSidebar",
            sidebarId: "learnSidebar",
            position: "left",
            label: "Guides",
            className: "navbar-item--learn",
          },
          {
            type: "docSidebar",
            sidebarId: "deepDiveSidebar",
            position: "left",
            label: "Architecture",
            className: "navbar-item--deep-dive",
          },
          {
            type: "docSidebar",
            sidebarId: "buildSidebar",
            position: "left",
            label: "Development",
            className: "navbar-item--build",
          },
          {
            type: "docSidebar",
            sidebarId: "componentsSidebar",
            position: "left",
            label: "Components",
            className: "navbar-item--components",
          },
          {
            type: "localeDropdown",
            position: "right",
          },
          {
            type: "html",
            position: "right",
            value:
              '<a href="https://github.com/DashAISoftware/DashAI" target="_blank" rel="noopener noreferrer" class="navbar-github-icon" aria-label="GitHub repository"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 98 96" width="20" height="20" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" clip-rule="evenodd" d="M48.854 0C21.839 0 0 22 0 49.217c0 21.756 13.993 40.172 33.405 46.69 2.427.49 3.316-1.059 3.316-2.362 0-1.141-.08-5.052-.08-9.127-13.59 2.934-16.42-5.867-16.42-5.867-2.184-5.704-5.42-7.17-5.42-7.17-4.448-3.015.324-3.015.324-3.015 4.934.326 7.523 5.052 7.523 5.052 4.367 7.496 11.404 5.378 14.235 4.074.404-3.178 1.699-5.378 3.074-6.6-10.839-1.141-22.243-5.378-22.243-24.283 0-5.378 1.94-9.778 5.014-13.2-.485-1.222-2.184-6.275.486-13.038 0 0 4.125-1.304 13.426 5.052a46.97 46.97 0 0 1 12.214-1.63c4.125 0 8.33.571 12.213 1.63 9.302-6.356 13.427-5.052 13.427-5.052 2.67 6.763.97 11.816.485 13.038 3.155 3.422 5.015 7.822 5.015 13.2 0 18.905-11.404 23.06-22.324 24.283 1.78 1.548 3.316 4.481 3.316 9.126 0 6.6-.08 11.897-.08 13.526 0 1.304.89 2.853 3.316 2.364 19.412-6.52 33.405-24.935 33.405-46.691C97.707 22 75.788 0 48.854 0z"/></svg><span class="navbar-github-icon__label">GitHub</span></a>',
          },
        ],
      },
      prism: {
        theme: prismThemes.light,
        darkTheme: prismThemes.dark,
        additionalLanguages: ["python", "bash", "json"],
      },
      colorMode: {
        defaultMode: "light",
        disableSwitch: false,
      },
      docs: {
        sidebar: {
          hideable: true,
          autoCollapseCategories: false,
        },
      },
    }),
};

module.exports = config;
