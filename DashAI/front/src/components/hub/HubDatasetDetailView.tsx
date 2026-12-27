import { Box, Typography } from "@mui/material";
import { useTheme, type SxProps, type Theme } from "@mui/material/styles";
import DatasetOutlinedIcon from "@mui/icons-material/DatasetOutlined";
import OpenInNewRoundedIcon from "@mui/icons-material/OpenInNewRounded";
import { useTranslation } from "react-i18next";
import TagChipList from "../shared/TagChip";
import LoadingText from "../shared/LoadingText";
import FactLine from "../models/session/FactLine";
import { dashButtonSx } from "../../styles/dashButton";
import { iconTileSx as iconTileSxJs } from "../../styles/surfaces";
import type { Datafile, DatasetEntry } from "../../api/hub";
import HubCrumb from "./HubCrumb";
import { HubDatasetButtons, HubDownloadCallout } from "./HubDatasetActions";
import type { HubDatasetInfo } from "./useHubDatasetInfo";
import { downloadStatusLabel, formatBytes, licenseFromTags } from "./hubUtils";
import { SourceLink } from "./HubDatasetRightBar";

const iconTileSx = iconTileSxJs as unknown as (
  theme: Theme,
  tone: string,
  size?: number,
) => SxProps<Theme>;

interface HubDatasetDetailViewProps {
  dataset: DatasetEntry;
  sourceName: string;
  sourceLabel: string;
  info: HubDatasetInfo | null;
  infoLoading: boolean;
  download: Datafile | null;
  starting: boolean;
  cancelling: boolean;
  onStartDownload: () => void;
  onCancelDownload: () => void;
  onStartImport: () => void;
  onBack: () => void;
}

const cleanText = (text: string) =>
  text
    .replace(/[ \t]+/g, " ")
    .replace(/\n\s*\n\s*/g, "\n\n")
    .trim();

export default function HubDatasetDetailView({
  dataset,
  sourceName,
  sourceLabel,
  info,
  infoLoading,
  download,
  starting,
  cancelling,
  onStartDownload,
  onCancelDownload,
  onStartImport,
  onBack,
}: HubDatasetDetailViewProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub", "common"]);
  const description = cleanText(info?.description || dataset.description || "");
  const tags = info?.tags ?? dataset.tags ?? [];
  const size = formatBytes(info?.size_bytes ?? dataset.size_bytes);
  const license = licenseFromTags(tags);
  const status = download?.status ?? null;

  const facts = [
    sourceLabel,
    size,
    license && t("hub:licenseAt", { license }),
    status ? downloadStatusLabel(t, status) : t("hub:notDownloaded"),
  ].filter(Boolean);

  const renderBody = () => {
    if (description) {
      return (
        <Typography
          variant="subtitle1"
          sx={{
            lineHeight: 1.65,
            color: "text.primary",
            whiteSpace: "pre-line",
            overflowWrap: "anywhere",
            maxWidth: 820,
          }}
        >
          {description}
        </Typography>
      );
    }
    if (infoLoading) {
      return (
        <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
          <LoadingText>{t("common:loading")}</LoadingText>
        </Typography>
      );
    }
    return (
      <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
        <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
          {t("hub:noDescription")}
        </Typography>
        {dataset.url && (
          <Box>
            <SourceLink href={dataset.url} />
          </Box>
        )}
      </Box>
    );
  };

  return (
    <Box sx={{ px: 5, pt: 3, pb: 8 }}>
      <HubCrumb
        sourceName={sourceName}
        sourceLabel={sourceLabel}
        items={[{ label: dataset.name }]}
        onBack={onBack}
      />
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
          flexWrap: "wrap",
          gap: 3,
        }}
      >
        <Box
          sx={
            [
              iconTileSx(theme, theme.palette.accent.brown, 44),
              { "& svg": { fontSize: "23px !important" } },
            ] as SxProps<Theme>
          }
        >
          <DatasetOutlinedIcon />
        </Box>
        <Box sx={{ flex: "1 1 320px", minWidth: 0 }}>
          <Typography
            variant="h2"
            component="h1"
            sx={{ overflowWrap: "anywhere" }}
          >
            {dataset.name}
          </Typography>
          <Box sx={{ mt: 1.5 }}>
            <FactLine items={facts} />
          </Box>
          {tags.length > 0 && <TagChipList tags={tags} sx={{ mt: 2.5 }} />}
        </Box>
        <Box
          data-tour="hub-dataset-add"
          sx={{
            display: "flex",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 2,
            flexShrink: 0,
            ml: "auto",
          }}
        >
          <HubDatasetButtons
            download={download}
            starting={starting}
            cancelling={cancelling}
            onStartDownload={onStartDownload}
            onCancelDownload={onCancelDownload}
            onStartImport={onStartImport}
          />
          {dataset.url && (
            <Box
              component="a"
              href={dataset.url}
              target="_blank"
              rel="noopener noreferrer"
              sx={[
                dashButtonSx(theme, "secondary"),
                { textDecoration: "none" },
              ]}
            >
              <OpenInNewRoundedIcon />
              {t("hub:viewOnSource")}
            </Box>
          )}
        </Box>
      </Box>

      <Box sx={{ mt: 4, maxWidth: 820, "&:empty": { display: "none" } }}>
        <HubDownloadCallout download={download} />
      </Box>

      <Box component="section" sx={{ mt: 6 }}>
        {renderBody()}
      </Box>
    </Box>
  );
}
