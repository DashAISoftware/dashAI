import React from "react";

// One line of the dashAI logo, with the same shape as the app and
// static/img/dashai-line-tile.svg.
const LINE_PATH =
  "M8.6 60.77C6.24 60.77 4.13 59.9 2.5 58.27C0.86 56.62 0.0 54.49 0.0 52.09L0.0 19.6C0.0 14.7 3.97 10.29 8.85 9.78L102.6 0.05C102.92 0.02 103.23 0.0 103.56 0.0C105.92 0.0 108.03 0.86 109.66 2.5C111.3 4.15 112.16 6.27 112.16 8.68L112.14 41.18C112.14 46.09 108.16 50.49 103.29 51L9.56 60.71C9.24 60.75 8.91 60.77 8.6 60.77Z";

/** Takes the text color. Its size is set with CSS, by width. */
export default function LogoLine({ className }) {
  return (
    <svg
      className={className}
      viewBox="0 0 112.16 60.77"
      fill="currentColor"
      aria-hidden="true"
      focusable="false"
    >
      <path d={LINE_PATH} />
    </svg>
  );
}
