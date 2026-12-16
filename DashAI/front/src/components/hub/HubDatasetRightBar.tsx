import type { ReactNode } from "react";
import { Box, Link, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import OpenInNewRoundedIcon from "@mui/icons-material/OpenInNewRounded";
import ArrowOutwardRoundedIcon from "@mui/icons-material/ArrowOutwardRounded";
import { useTranslation } from "react-i18next";
import DetailsSideBar, { DetailsTitle } from "../shared/DetailsSideBar";
import { SpecStatus } from "../shared/SpecSheet";
import TagChipList from "../shared/TagChip";
import DashButton from "../shared/DashButton";
import LoadingText from "../shared/LoadingText";
import { InfoGrid, InfoHeading } from "../models/session/InfoSheet";
import type { Datafile, DatasetEntry } from "../../api/hub";
import HubDownloadStatus from "./HubDownloadStatus";
import { HubDatasetButtons, HubDownloadCallout } from "./HubDatasetActions";
import type { HubDatasetInfo } from "./useHubDatasetInfo";
import { formatBytes, licenseFromTags } from "./hubUtils";

interface HubDatasetRightBarProps {
  dataset: DatasetEntry | null;
  sourceLabel: string;
  info: HubDatasetInfo | null;
  infoLoading: boolean;
  download: Datafile | null;
  downloadLoading: boolean;
  onStartDownload: () => void;
  onCancelDownload: () => void;
  cancelling: boolean;
  activeTags: string[];
  onTagClick: (tag: string) => void;
  onStartImport: () => void;
  onOpen?: () => void;
  pageOpen?: boolean;
}

export function HubDetailText({ text }: { text: string }) {
  return (
    <Typography
      variant="subtitle2"
      sx={{
        color: "text.secondary",
        whiteSpace: "pre-line",
        overflowWrap: "anywhere",
      }}
    >
      {text
        .replace(/[ \t]+/g, " ")
        .replace(/\n\s*\n\s*/g, "\n\n")
        .trim()}
    </Typography>
  );
}

export function SourceLink({ href }: { href: string }) {
  const { t } = useTranslation(["hub"]);
  return (
    <Link
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      underline="hover"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1,
        fontSize: 13,
        fontWeight: 500,
      }}
    >
      {t("hub:viewOnSource")}
      <OpenInNewRoundedIcon sx={{ fontSize: 15 }} />
    </Link>
  );
}

export function HubRightBarShell({
  children,
  empty,
  dataTour,
}: {
  children?: ReactNode;
  empty: boolean;
  dataTour?: string;
}) {
  const { t } = useTranslation(["hub"]);
  return (
    <DetailsSideBar
      title={t("hub:datasetDetails")}
      emptyText={t("hub:selectDatasetToPreview")}
      empty={empty}
      dataTour={dataTour}
    >
      {children}
    </DetailsSideBar>
  );
}

export function HubItemTitle({ name }: { name: string }) {
  return (
    <Typography variant="h5" component="h3" sx={{ overflowWrap: "anywhere" }}>
      {name}
    </Typography>
  );
}

export default function HubDatasetRightBar({
  dataset,
  sourceLabel,
  info,
  infoLoading,
  download,
  downloadLoading,
  onStartDownload,
  onCancelDownload,
  cancelling,
  activeTags,
  onTagClick,
  onStartImport,
  onOpen,
  pageOpen = false,
}: HubDatasetRightBarProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub", "common"]);

  if (!dataset) return <HubRightBarShell empty />;

  const description = info?.description || dataset.description;
  const tags = info?.tags ?? dataset.tags ?? [];
  const sizeBytes = info?.size_bytes ?? dataset.size_bytes;
  const status = download?.status ?? null;
  const license = licenseFromTags(tags);

  const cells = [
    {
      key: "source",
      label: t("hub:source"),
      value: sourceLabel,
      truncate: true,
    },
    {
      key: "size",
      label: t("hub:size"),
      value: infoLoading ? (
        <LoadingText>{t("common:loading")}</LoadingText>
      ) : (
        (formatBytes(sizeBytes) ?? t("hub:notAvailable"))
      ),
      mono: !infoLoading && Boolean(formatBytes(sizeBytes)),
    },
    ...(license
      ? [
          {
            key: "license",
            label: t("hub:license"),
            value: license,
            mono: true,
            truncate: true,
          },
        ]
      : []),
    {
      key: "status",
      label: t("hub:status"),
      value: status ? (
        <HubDownloadStatus status={status} />
      ) : (
        <SpecStatus
          label={t("hub:notDownloaded")}
          tone={theme.palette.text.disabled}
        />
      ),
    },
  ];

  return (
    <HubRightBarShell empty={false}>
      <DetailsTitle
        title={dataset.name}
        actions={
          <>
            {!pageOpen && (
              <Box
                data-tour="hub-dataset-add"
                sx={{ mt: 3, display: "flex", flexDirection: "column", gap: 3 }}
              >
                <HubDownloadCallout download={download} />
                <Box
                  sx={{
                    display: "flex",
                    flexWrap: "wrap",
                    alignItems: "center",
                    gap: 1.5,
                  }}
                >
                  <Box
                    data-tour="hub-dataset-action"
                    sx={{ display: "flex", flexWrap: "wrap", gap: 1.5 }}
                  >
                    <HubDatasetButtons
                      download={download}
                      starting={downloadLoading}
                      cancelling={cancelling}
                      onStartDownload={onStartDownload}
                      onCancelDownload={onCancelDownload}
                      onStartImport={onStartImport}
                    />
                  </Box>
                  {onOpen && (
                    <DashButton
                      tone="secondary"
                      startIcon={<ArrowOutwardRoundedIcon />}
                      onClick={onOpen}
                    >
                      {t("hub:openDatafile")}
                    </DashButton>
                  )}
                </Box>
              </Box>
            )}
            {dataset.url && (
              <Box sx={{ mt: 3 }}>
                <SourceLink href={dataset.url} />
              </Box>
            )}
          </>
        }
      />
      {onOpen && description && (
        <Box component="section">
          <InfoHeading>{t("hub:description")}</InfoHeading>
          <HubDetailText text={description} />
        </Box>
      )}
      <Box component="section">
        <InfoHeading>{t("hub:details")}</InfoHeading>
        <InfoGrid cells={cells} minCellWidth={150} />
      </Box>
      {tags.length > 0 && (
        <Box component="section">
          <InfoHeading>{t("hub:tags")}</InfoHeading>
          <TagChipList
            tags={tags}
            selected={activeTags}
            onTagClick={onTagClick}
          />
        </Box>
      )}
    </HubRightBarShell>
  );
}
