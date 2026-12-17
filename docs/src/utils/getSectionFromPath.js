/** Return the docs section of a path, which sets its color. */
export default function getSectionFromPath(pathname) {
  if (!pathname) {
    return undefined;
  }

  // Strip locale prefix e.g. /es/, /fr/
  const path = `${pathname}/`.replace(/^\/[a-z]{2}(-[A-Z]{2})?\//, "/");

  if (path.startsWith("/discover/")) return "discover";
  if (path.startsWith("/learn/")) return "learn";
  if (path.startsWith("/deep-dive/")) return "deep-dive";
  if (path.startsWith("/build/")) return "build";
  if (path.startsWith("/components/")) return "components";

  return undefined;
}
