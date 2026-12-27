import { Box, Breadcrumbs, IconButton, Link, Typography } from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import { useTranslation } from "react-i18next";

export interface CrumbItem {
  label: string;
  onClick?: () => void;
}

interface BackCrumbProps {
  items: CrumbItem[];
  onBack?: () => void;
}

export default function BackCrumb({ items, onBack }: BackCrumbProps) {
  const { t } = useTranslation(["common"]);
  const parent = [...items.slice(0, -1)].reverse().find((item) => item.onClick);
  const back = onBack ?? parent?.onClick;
  const last = items.length - 1;
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 1,
        minHeight: 30,
        mb: 3,
      }}
    >
      {back && (
        <IconButton
          size="small"
          aria-label={t("common:back")}
          onClick={back}
          sx={{ color: "text.secondary" }}
        >
          <ArrowBackIcon fontSize="small" />
        </IconButton>
      )}
      <Breadcrumbs
        aria-label={t("common:breadcrumb")}
        sx={{ fontSize: "subtitle2.fontSize", minWidth: 0 }}
      >
        {items.map((item, index) =>
          index === last || !item.onClick ? (
            <Typography
              variant="subtitle2"
              key={`${index}-${item.label}`}
              noWrap
              aria-current={index === last ? "page" : undefined}
              sx={{
                color: index === last ? "text.primary" : "text.secondary",
                fontWeight: index === last ? 500 : 400,
              }}
            >
              {item.label}
            </Typography>
          ) : (
            <Link
              key={`${index}-${item.label}`}
              component="button"
              type="button"
              underline="hover"
              color="inherit"
              onClick={item.onClick}
              sx={{ fontSize: "subtitle2.fontSize" }}
            >
              {item.label}
            </Link>
          ),
        )}
      </Breadcrumbs>
    </Box>
  );
}
