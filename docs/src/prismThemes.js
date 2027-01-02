const { themes } = require("prism-react-renderer");

/* The code themes of the app (One Light and One Dark). The colors below are
   the ones with a contrast under 4.5 on the code background: same hue, with
   the lightness changed until they pass. */
const READABLE_COLORS = {
  light: {
    "hsl(230, 4%, 64%)": "#696b72",
    "hsl(35, 99%, 36%)": "#985901",
    "hsl(5, 74%, 59%)": "#cc2d1e",
    "hsl(119, 34%, 47%)": "#3c783b",
    "hsl(221, 87%, 60%)": "#1a5eef",
    "hsl(198, 99%, 37%)": "#0172a2",
  },
  dark: {
    "hsl(220, 10%, 40%)": "#868e9c",
  },
};

function withReadableColors(theme, colors) {
  const { color, backgroundColor } = theme.plain;
  return {
    plain: { color, backgroundColor },
    styles: theme.styles.map(({ style, ...rule }) => ({
      ...rule,
      style: { ...style, color: colors[style.color] ?? style.color },
    })),
  };
}

module.exports = {
  light: withReadableColors(themes.oneLight, READABLE_COLORS.light),
  dark: withReadableColors(themes.oneDark, READABLE_COLORS.dark),
};
