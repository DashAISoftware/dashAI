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

export const dataTableHeadSx = (theme) => ({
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
  "&[data-pinned='true']": { opacity: 1 },
  "& .Mui-TableHeadCell-Content-Labels": { pl: 0 },
  "& .Mui-TableHeadCell-Content-Wrapper": { minWidth: 0 },
});

export const dataTableBodyCellSx = (theme) => ({
  py: 1.25,
  px: 2,
  fontSize: "subtitle2.fontSize",
  whiteSpace: "pre",
  borderBottom: `1px solid ${theme.palette.divider}`,
  "&[data-pinned='true']": { opacity: 1 },
});

export const dataTableRowSx = (theme) => {
  const tint = alpha(theme.palette.primary.main, 0.05);
  return {
    cursor: "pointer",
    "& td": { backgroundColor: "transparent" },
    "& td[data-pinned='true']": {
      backgroundColor: theme.palette.background.paper,
      boxShadow: `inset 1px 0 0 ${theme.palette.divider}`,
    },
    "&:last-of-type td": { borderBottom: "none" },
    "&:hover td": { backgroundColor: tint },
    "&:hover td[data-pinned='true']": {
      background: `linear-gradient(${tint}, ${tint}), ${theme.palette.background.paper}`,
    },
  };
};
