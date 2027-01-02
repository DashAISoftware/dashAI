import React from "react";
import Translate, { translate } from "@docusaurus/Translate";

/** Field to filter the pages of the sidebar, with a note when none matches. */
export default function SidebarFilter({ text, onChange, isEmpty }) {
  const label = translate({
    id: "sidebar.filter.label",
    message: "Filter components",
  });

  return (
    <div className="sidebar-filter">
      <input
        type="search"
        value={text}
        placeholder={label}
        aria-label={label}
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => onChange(event.target.value)}
      />
      <p role="status">
        {isEmpty && (
          <Translate id="sidebar.filter.empty">
            No component matches this text.
          </Translate>
        )}
      </p>
    </div>
  );
}
