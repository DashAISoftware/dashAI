import React from "react";
import useBaseUrl from "@docusaurus/useBaseUrl";

/**
 * Link that downloads a file of static/files with its own name. The base URL
 * includes the language (/es/), so the link works in every version of the site.
 */
export default function Download({ file }) {
  return (
    <a href={useBaseUrl(`/files/${file}`)} download={file}>
      {file}
    </a>
  );
}
