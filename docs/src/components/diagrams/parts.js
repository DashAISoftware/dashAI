import React from "react";
import "../../css/diagrams.css";

const ICON_PATHS = {
  computer: "M5 5h14v10H5zM2 19h20",
  screen: "M3 4h18v12H3zM8 20h8M12 16v4",
  server: "M4 4h16v7H4zM4 13h16v7H4zM8 7.5h.01M8 16.5h.01",
  worker:
    "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1",
  database:
    "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  component: "M4 4h16v16H4zM9 4a3 3 0 0 0 6 0",
  model:
    "M12 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM5 4a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM19 4a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM12 18a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM6.6 7.3l3.8 3.4M17.4 7.3l-3.8 3.4M12 14v4",
  data: "M4 5h16v14H4zM4 10h16M10 5v14",
  evaluation:
    "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9zM12 12h.01",
  explain:
    "M9 17h6M10 21h4M8.5 14.5a6 6 0 1 1 7 0c-.4.5-.5 1.5-.5 2.5H9c0-1-.1-2-.5-2.5z",
  generative:
    "M11 4l1.8 5.2L18 11l-5.2 1.8L11 18l-1.8-5.2L4 11l5.2-1.8zM19 16v5M16.5 18.5h5",
  job: "M7 5l11 7-11 7z",
  registry: "M5 5a2 2 0 0 1 2-2h12v18H7a2 2 0 0 1-2-2zM5 17a2 2 0 0 1 2-2h12",
  form: "M4 3h16v18H4zM8 8h8M8 12h8M8 16h5",
};

export function Icon({ name }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={ICON_PATHS[name]} />
    </svg>
  );
}

// `color` is blue, or the accent of a module of the app: amber (Data) or teal (Generative).
export function Box({ icon, color = "blue", title, text, code, className }) {
  return (
    <div className={`diagram-box ${className ?? ""}`}>
      <span className={`diagram-icon diagram-icon--${color}`}>
        <Icon name={icon} />
      </span>
      <div className="diagram-box__body">
        <strong>{title}</strong>
        {text && <span>{text}</span>}
        {code && <code>{code}</code>}
      </div>
    </div>
  );
}

// `direction` is one of right, left, down or up.
export function Arrow({ direction, children }) {
  return (
    <span className={`diagram-arrow diagram-arrow--${direction}`}>
      <span className="diagram-arrow__label">{children}</span>
      <span className="diagram-arrow__line" />
    </span>
  );
}

export function Diagram({ caption, className, children }) {
  return (
    <figure className={`diagram ${className}`}>
      {children}
      <figcaption>{caption}</figcaption>
    </figure>
  );
}
