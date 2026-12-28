import React from "react";
import MDXComponents from "@theme-original/MDXComponents";
import AppIcon from "@site/src/components/AppIcon";
import Download from "@site/src/components/Download";

/** Table in a frame, which scrolls sideways when the table is too wide. */
function Table(props) {
  return (
    <div className="table-frame">
      <table {...props} />
    </div>
  );
}

export default { ...MDXComponents, Download, table: Table, AppIcon };
