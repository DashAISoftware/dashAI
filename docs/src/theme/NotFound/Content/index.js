import React from "react";
import Link from "@docusaurus/Link";
import Translate from "@docusaurus/Translate";

/** 404 page, with the design of the empty states of the app. */
export default function NotFoundContent() {
  return (
    <main className="not-found">
      <div className="not-found__box">
        <span className="not-found__mark" />
        <h1>
          <Translate id="notFound.title">Page not found</Translate>
        </h1>
        <p>
          <Translate id="notFound.text">
            The address may be wrong, or the page may have been moved.
          </Translate>
        </p>
        <Link to="/">
          <Translate id="notFound.link">Go to the documentation home</Translate>
        </Link>
      </div>
    </main>
  );
}
