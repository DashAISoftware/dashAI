import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import { useTranslation } from "react-i18next";
import ComponentSelector from "../custom/ComponentSelector";
import type { PickableComponent } from "../custom/componentTypes";
import StepperNavigationFooter from "../shared/StepperNavigationFooter";
import OperationState from "../models/runResults/OperationState";
import LoadingText from "../shared/LoadingText";
import Callout from "../shared/Callout";
import DashButton from "../shared/DashButton";
import HubCrumb from "./HubCrumb";

interface HubSourcesProps {
  sources: PickableComponent[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  selected: PickableComponent | null;
  onSelect: (source: PickableComponent) => void;
  onBack: () => void;
  onOpen: () => void;
  tourRunning: boolean;
  tourSource: string;
}

export default function HubSources({
  sources,
  loading,
  error,
  onRetry,
  selected,
  onSelect,
  onBack,
  onOpen,
  tourRunning,
  tourSource,
}: HubSourcesProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub", "common"]);
  const failed = !loading && error !== null;

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        height: "100%",
        minHeight: 0,
        px: 5,
        pt: 3,
      }}
    >
      <HubCrumb />
      <Box sx={{ mb: 4 }}>
        <Typography
          component="h1"
          sx={{ fontSize: 20, fontWeight: 700, letterSpacing: "-0.01em" }}
        >
          {t("hub:selectSourceTitle")}
        </Typography>
        <Typography
          sx={{
            fontSize: 13.5,
            color: "text.secondary",
            mt: 0.5,
            maxWidth: 760,
          }}
        >
          {t("hub:selectSourceSubtitle")}
        </Typography>
      </Box>
      <Box
        sx={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column" }}
      >
        {loading ? (
          <OperationState kind="loading" minHeight={220} loadingMark>
            <LoadingText>{t("hub:loadingSources")}</LoadingText>
          </OperationState>
        ) : failed ? (
          <Callout
            tone={theme.palette.error.main}
            Icon={ErrorOutlineRoundedIcon}
            title={t("hub:sourcesError")}
            action={
              <DashButton startIcon={<ReplayRoundedIcon />} onClick={onRetry}>
                {t("hub:retry")}
              </DashButton>
            }
          >
            {error && (
              <Typography
                sx={{
                  mt: 1,
                  fontSize: 12,
                  color: "text.secondary",
                  fontFamily: '"Geist Mono", monospace',
                  overflowWrap: "anywhere",
                }}
              >
                {error}
              </Typography>
            )}
          </Callout>
        ) : (
          <ComponentSelector
            components={sources}
            selected={selected}
            onSelect={onSelect}
            categoryKey="category"
            countKey="sourcesAvailable"
            flat
            searchPlaceholder={t("hub:searchSources")}
            emptyText={t("hub:noSources")}
            tourDataFor={tourRunning ? "hub-source-example" : null}
            tourDataMatchFn={(component) => component.name === tourSource}
          />
        )}
      </Box>
      <StepperNavigationFooter
        bottomGap
        onBack={onBack}
        onNext={onOpen}
        nextDisabled={!selected}
        nextDataTour="hub-source-next-button"
      />
    </Box>
  );
}
