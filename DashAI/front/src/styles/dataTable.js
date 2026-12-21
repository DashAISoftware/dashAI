import { alpha } from "@mui/material/styles";

export const dataTablePaperProps = (theme) => ({
  elevation: 0,
  sx: {
    display: "flex",
    flexDirection: "column",
    border: `1px solid ${theme.palette.ui.border}`,
    borderRadius: `${theme.layout.radius.surface}px`,
    overflow: "hidden",
    backgroundImage: "none",
  },
});

export const DATA_TABLE_HEAD_TRACKING = "0.12em";

const pinnedEdgeShadow = (theme, column) => {
  const side = column?.getIsPinned();
  if (side === "left" && column.getIsLastColumn("left")) {
    return `inset -1px 0 0 ${theme.palette.divider}`;
  }
  if (side === "right" && column.getIsFirstColumn("right")) {
    return `inset 1px 0 0 ${theme.palette.divider}`;
  }
  return "none";
};

const pinnedCellSx = (theme, column) => ({
  "&[data-pinned='true']": {
    opacity: 1,
    boxShadow: pinnedEdgeShadow(theme, column),
    "&::before": { backgroundColor: "transparent" },
  },
});

export const dataTableHeadSx = (theme, column) => ({
  py: 1.5,
  px: 2,
  fontFamily: "fontFamilyMono",
  fontSize: "sectionLabel.fontSize",
  fontWeight: 500,
  letterSpacing: DATA_TABLE_HEAD_TRACKING,
  textTransform: "uppercase",
  color: "text.secondary",
  bgcolor: "background.paper",
  borderBottom: `1px solid ${theme.palette.divider}`,
  ...pinnedCellSx(theme, column),
  "& .Mui-TableHeadCell-Content-Labels": { pl: 0 },
  "& .Mui-TableHeadCell-Content-Wrapper": { minWidth: 0 },
});

export const dataTableBodyCellSx = (theme, column) => ({
  py: 1.25,
  px: 2,
  fontSize: "subtitle2.fontSize",
  whiteSpace: "pre",
  borderBottom: `1px solid ${theme.palette.divider}`,
  ...pinnedCellSx(theme, column),
});

export const dataTableRowSx = (theme, rowColor = "transparent") => {
  const tint = alpha(theme.palette.primary.main, 0.05);
  const layer = (color) => `linear-gradient(${color}, ${color})`;
  const paper = theme.palette.background.paper;
  return {
    cursor: "pointer",
    backgroundColor: rowColor,
    "& td": { backgroundColor: "transparent" },
    "& td[data-pinned='true']": {
      background: `${layer(rowColor)}, ${paper}`,
      "&::before": { backgroundColor: "transparent" },
    },
    "&:last-of-type td": { borderBottom: "none" },
    "&:hover td": { backgroundColor: tint },
    "&:hover td[data-pinned='true']": {
      background: `${layer(tint)}, ${layer(rowColor)}, ${paper}`,
    },
  };
};
