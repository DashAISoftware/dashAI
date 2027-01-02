const fs = require("fs");
const path = require("path");

const STATIC_DIR = path.join(__dirname, "..", "..", "static");

/**
 * Shows the dark version of an image in dark mode. For `/img/a.webp`, it looks
 * for `/img/a-dark.webp` in the static folder and adds it next to the light one.
 * The CSS shows only the one of the current theme.
 */
module.exports = function darkImages() {
  function visit(node) {
    if (!node.children) return;
    node.children = node.children.flatMap((child) => {
      visit(child);
      if (child.type !== "image" || !child.url.startsWith("/")) return [child];
      const dark = child.url.replace(/(\.\w+)$/, "-dark$1");
      if (dark === child.url || !fs.existsSync(path.join(STATIC_DIR, dark))) {
        return [child];
      }
      return [
        { ...child, url: `${child.url}#light-only` },
        { ...child, url: `${dark}#dark-only` },
      ];
    });
  }
  return visit;
};
