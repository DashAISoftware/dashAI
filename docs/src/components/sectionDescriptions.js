import React from "react";
import Translate from "@docusaurus/Translate";

// One line about each section, by sidebar id. Used in the home and in the
// mobile menu.
export default {
  discoverSidebar: (
    <Translate id="home.section.discover.desc">
      What dashAI is and how to get started.
    </Translate>
  ),
  learnSidebar: (
    <Translate id="home.section.learn.desc">
      Step by step guides for each module.
    </Translate>
  ),
  deepDiveSidebar: (
    <Translate id="home.section.deepDive.desc">
      How dashAI works internally.
    </Translate>
  ),
  buildSidebar: (
    <Translate id="home.section.build.desc">
      How to modify and extend dashAI.
    </Translate>
  ),
  componentsSidebar: (
    <Translate id="home.section.components.desc">
      An entry for each component, with its parameters.
    </Translate>
  ),
};
