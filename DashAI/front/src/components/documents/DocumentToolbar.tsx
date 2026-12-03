import type { ComponentType, ReactNode } from "react";
import {
  Box,
  FormControlLabel,
  IconButton,
  Switch,
  Tab,
  Tooltip,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { useTranslation } from "react-i18next";
import PillTabsView from "../shared/PillTabs";

const PillTabs = PillTabsView as unknown as ComponentType<{
  minHeight?: string;
  value: number;
  onChange: (event: unknown, value: number) => void;
  children: ReactNode;
}>;

interface PageNavigatorProps {
  page: number | null;
  totalPages: number;
  hasPrevious: boolean;
  hasNext: boolean;
  onPrevious: () => void;
  onNext: () => void;
}

function PageNavigator({
  page,
  totalPages,
  hasPrevious,
  hasNext,
  onPrevious,
  onNext,
}: PageNavigatorProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const arrow = (
    label: string,
    disabled: boolean,
    onClick: () => void,
    icon: ReactNode,
  ) => (
    <Tooltip title={label}>
      <span>
        <IconButton
          size="small"
          aria-label={label}
          onClick={onClick}
          disabled={disabled}
          sx={{ borderRadius: `${theme.layout.radius.control}px` }}
        >
          {icon}
        </IconButton>
      </span>
    </Tooltip>
  );
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 0.5,
        height: 32,
        px: 0.5,
        borderRadius: `${theme.layout.radius.control}px`,
        border: `1px solid ${theme.palette.ui.borderMed}`,
      }}
    >
      {arrow(
        t("datasets:document.previousPage"),
        !hasPrevious,
        onPrevious,
        <ChevronLeftIcon fontSize="small" />,
      )}
      <Typography
        aria-live="polite"
        sx={{
          minWidth: 96,
          fontSize: 12.5,
          fontWeight: 500,
          textAlign: "center",
          fontVariantNumeric: "tabular-nums",
        }}
      >
        {t("datasets:document.pageOf", { page, total: totalPages })}
      </Typography>
      {arrow(
        t("datasets:document.nextPage"),
        !hasNext,
        onNext,
        <ChevronRightIcon fontSize="small" />,
      )}
    </Box>
  );
}

interface DocumentToolbarProps {
  tab: number;
  onTabChange: (tab: number) => void;
  imageCount: number;
  showKinds: boolean;
  onShowKindsChange: (show: boolean) => void;
  page: number | null;
  totalPages: number;
  pages: number[];
  onPageChange: (page: number) => void;
}

export default function DocumentToolbar({
  tab,
  onTabChange,
  imageCount,
  showKinds,
  onShowKindsChange,
  page,
  totalPages,
  pages,
  onPageChange,
}: DocumentToolbarProps) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets"]);
  const isImages = tab === 2;
  const index = page === null ? -1 : pages.indexOf(page);
  return (
    <Box
      sx={{
        position: "sticky",
        top: 0,
        zIndex: 2,
        mx: -5,
        px: 5,
        py: 2,
        bgcolor: "background.paper",
        borderBottom: `1px solid ${theme.palette.divider}`,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 2,
        flexWrap: "wrap",
      }}
    >
      <PillTabs
        minHeight="40px"
        value={tab}
        onChange={(_, value) => onTabChange(value)}
      >
        <Tab label={t("datasets:document.viewDocument")} />
        <Tab label={t("datasets:document.viewStructure")} />
        <Tab
          label={t("datasets:document.tabImage", { total: imageCount })}
          disabled={!imageCount}
        />
      </PillTabs>

      <Box sx={{ display: "flex", alignItems: "center", gap: 3 }}>
        {tab === 0 && (
          <Tooltip title={t("datasets:document.showKindsHint")}>
            <FormControlLabel
              sx={{ mr: 0, gap: 1 }}
              control={
                <Switch
                  size="small"
                  checked={showKinds}
                  onChange={(event) => onShowKindsChange(event.target.checked)}
                />
              }
              label={
                <Typography sx={{ fontSize: 12.5, fontWeight: 500 }}>
                  {t("datasets:document.showKinds")}
                </Typography>
              }
            />
          </Tooltip>
        )}
        {!isImages && pages.length > 1 && index !== -1 && (
          <PageNavigator
            page={page}
            totalPages={totalPages}
            hasPrevious={index > 0}
            hasNext={index < pages.length - 1}
            onPrevious={() => onPageChange(pages[index - 1])}
            onNext={() => onPageChange(pages[index + 1])}
          />
        )}
      </Box>
    </Box>
  );
}
