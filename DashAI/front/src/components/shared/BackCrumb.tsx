import { Box, Breadcrumbs, IconButton, Link, Typography } from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import { useTranslation } from "react-i18next";

interface BackCrumbProps {
  rootLabel: string;
  onRoot: () => void;
  current?: string | null;
}

export default function BackCrumb({
  rootLabel,
  onRoot,
  current,
}: BackCrumbProps) {
  const { t } = useTranslation(["common"]);
  return (
    <Box sx={{ display: "flex", alignItems: "center", gap: 1, mb: 3 }}>
      <IconButton
        size="small"
        aria-label={t("common:back")}
        onClick={onRoot}
        sx={{ color: "text.secondary" }}
      >
        <ArrowBackIcon fontSize="small" />
      </IconButton>
      <Breadcrumbs sx={{ fontSize: 13, minWidth: 0 }}>
        <Link
          component="button"
          type="button"
          underline="hover"
          color="inherit"
          onClick={onRoot}
          sx={{ fontSize: 13 }}
        >
          {rootLabel}
        </Link>
        {current && (
          <Typography
            noWrap
            sx={{ fontSize: 13, color: "text.primary", fontWeight: 500 }}
          >
            {current}
          </Typography>
        )}
      </Breadcrumbs>
    </Box>
  );
}
