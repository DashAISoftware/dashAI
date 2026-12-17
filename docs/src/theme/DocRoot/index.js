import React from "react";
import Head from "@docusaurus/Head";
import DocRoot from "@theme-original/DocRoot";
import getSectionFromPath from "@site/src/utils/getSectionFromPath";

/** Set the section color for the whole page, at every screen size. */
export default function DocRootWrapper(props) {
  return (
    <>
      <Head>
        <html data-section={getSectionFromPath(props.location.pathname)} />
      </Head>
      <DocRoot {...props} />
    </>
  );
}
