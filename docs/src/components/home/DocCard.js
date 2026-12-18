import React from "react";
import Link from "@docusaurus/Link";
import LogoLine from "../logo/LogoLine";

// Same icons as the documentation cards on www.dash-ai.com, plus `components`.
const ICON_PATHS = {
  discover: "M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2zM4 19a2 2 0 0 1 2-2h12",
  learn: "M2 9l10-5 10 5-10 5zM6 11v5c3 2 9 2 12 0v-5",
  "deep-dive": "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5",
  build: "M8 7l-5 5 5 5M16 7l5 5-5 5",
  components: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
};

function StrokeIcon({ path, className }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={path} />
    </svg>
  );
}

function Topics({ topics }) {
  return (
    <ul>
      {topics.map((topic) => (
        <li key={topic.props.id}>
          <LogoLine />
          {topic}
        </li>
      ))}
    </ul>
  );
}

// Same design as the Home cards of the app. `id` is the docs section and sets
// the icon and the color. `wide` is the one row version, like the app's Plugins
// card, and can have a `note` under the description.
export default function DocCard({ id, to, title, desc, note, topics, wide }) {
  const icon = (
    <span className="doc-card__icon">
      <StrokeIcon path={ICON_PATHS[id]} />
    </span>
  );
  const arrow = (
    <StrokeIcon className="doc-card__arrow" path="M5 12h14M13 6l6 6-6 6" />
  );

  if (wide) {
    return (
      <Link to={to} className={`doc-card doc-card--${id} doc-card--wide`}>
        {icon}
        <div className="doc-card__body">
          <h2>{title}</h2>
          <p>{desc}</p>
          {note && <p className="doc-card__note">{note}</p>}
          <Topics topics={topics} />
        </div>
        {arrow}
      </Link>
    );
  }

  return (
    <Link to={to} className={`doc-card doc-card--${id}`}>
      <div className="doc-card__top">
        {icon}
        <h2>{title}</h2>
        <span className="doc-card__lines">
          <LogoLine />
          <LogoLine />
          <LogoLine />
        </span>
      </div>
      <p>{desc}</p>
      <div className="doc-card__bottom">
        <Topics topics={topics} />
        {arrow}
      </div>
    </Link>
  );
}
