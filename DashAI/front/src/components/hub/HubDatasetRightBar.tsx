import { useEffect, useState, type ReactNode } from "react";
import { Box, CircularProgress, Link, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import CloudDownloadOutlinedIcon from "@mui/icons-material/CloudDownloadOutlined";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import DoNotDisturbOnOutlinedIcon from "@mui/icons-material/DoNotDisturbOnOutlined";
import OpenInNewRoundedIcon from "@mui/icons-material/OpenInNewRounded";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import TagChipList from "../shared/TagChip";
import Callout from "../shared/Callout";
import DashButton from "../shared/DashButton";
import LoadingText from "../shared/LoadingText";
import ExpandableDetail from "../shared/ExpandableDetail";
import { InfoGrid, InfoHeading } from "../models/session/InfoSheet";
import {
  getDatasetInfo,
  type Datafile,
  type DatasetEntry,
} from "../../api/hub";
import HubDownloadStatus from "./HubDownloadStatus";
import { formatBytes } from "./hubUtils";

interface DatasetInfo {
  description?: string;
  tags?: string[];
  size_bytes?: number | null;
}

interface HubDatasetRightBarProps {
  dataset: DatasetEntry | null;
  sourceName: string;
  sourceLabel: string;
  download: Datafile | null;
  downloadLoading: boolean;
  onStartDownload: () => void;
  onCancelDownload: () => void;
  cancelling: boolean;
  activeTags: string[];
  onTagClick: (tag: string) => void;
  onStartImport: () => void;
}

export function HubDetailText({ text }: { text: string }) {
  return (
    <Typography
      sx={{
        fontSize: 13,
        lineHeight: 1.6,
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
    <SideBar data-tour={dataTour}>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <RightBarHeader
          title={t("hub:datasetDetails")}
          Icon={InfoOutlinedIcon}
        />
        {empty ? (
          <Box
            sx={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              p: 6,
            }}
          >
            <Typography
              sx={{
                fontSize: 13,
                color: "text.secondary",
                textAlign: "center",
              }}
            >
              {t("hub:selectDatasetToPreview")}
            </Typography>
          </Box>
        ) : (
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", px: 3, py: 4 }}>
            <Box sx={{ display: "flex", flexDirection: "column", gap: 5 }}>
              {children}
            </Box>
          </Box>
        )}
      </Box>
    </SideBar>
  );
}

export function HubItemTitle({ name }: { name: string }) {
  return (
    <Typography
      component="h3"
      sx={{
        fontSize: 16,
        fontWeight: 700,
        lineHeight: 1.35,
        overflowWrap: "anywhere",
      }}
    >
      {name}
    </Typography>
  );
}

export default function HubDatasetRightBar({
  dataset,
  sourceName,
  sourceLabel,
  download,
  downloadLoading,
  onStartDownload,
  onCancelDownload,
  cancelling,
  activeTags,
  onTagClick,
  onStartImport,
}: HubDatasetRightBarProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub", "common"]);
  const [info, setInfo] = useState<DatasetInfo | null>(null);
  const [infoLoading, setInfoLoading] = useState(false);

  useEffect(() => {
    if (!dataset) {
      setInfo(null);
      setInfoLoading(false);
      return undefined;
    }
    let active = true;
    setInfo(null);
    setInfoLoading(true);
    getDatasetInfo(sourceName, dataset.id)
      .then((value) => {
        if (active) setInfo(value as DatasetInfo);
      })
      .catch(() => {
        if (active) setInfo({});
      })
      .finally(() => {
        if (active) setInfoLoading(false);
      });
    return () => {
      active = false;
    };
  }, [dataset?.id, sourceName]);

  if (!dataset) return <HubRightBarShell empty />;

  const description = info?.description || dataset.description;
  const tags = info?.tags ?? dataset.tags ?? [];
  const sizeBytes = info?.size_bytes ?? dataset.size_bytes;
  const status = download?.status ?? null;

  const renderAction = () => {
    if (downloadLoading) {
      return (
        <DashButton tone="primary" disabled>
          <CircularProgress size={14} color="inherit" />
          <LoadingText>{t("hub:startingDownload")}</LoadingText>
        </DashButton>
      );
    }
    if (!download) {
      return (
        <DashButton
          tone="primary"
          startIcon={<CloudDownloadOutlinedIcon />}
          onClick={onStartDownload}
        >
          {t("hub:downloadToDashAI")}
        </DashButton>
      );
    }
    if (status === "downloading") {
      return (
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1.5 }}>
          <DashButton tone="primary" disabled>
            <CircularProgress size={14} color="inherit" />
            <LoadingText>{t("hub:downloading")}</LoadingText>
          </DashButton>
          {download.job_id && (
            <DashButton
              tone="secondary"
              startIcon={<CloseRoundedIcon />}
              onClick={onCancelDownload}
              disabled={cancelling}
            >
              {t("hub:cancelDownload")}
            </DashButton>
          )}
        </Box>
      );
    }
    if (status === "error" || status === "cancelled") {
      const cancelled = status === "cancelled";
      return (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
          <Callout
            tone={
              cancelled
                ? theme.palette.cancelled.text
                : theme.palette.error.main
            }
            Icon={
              cancelled ? DoNotDisturbOnOutlinedIcon : ErrorOutlineRoundedIcon
            }
            title={
              cancelled ? t("hub:downloadCancelled") : t("hub:downloadFailed")
            }
          >
            {!cancelled && (
              <Box
                sx={{
                  mt: 1,
                  display: "flex",
                  flexDirection: "column",
                  gap: 1,
                }}
              >
                <Typography
                  sx={{
                    fontSize: 12,
                    lineHeight: 1.5,
                    color: "text.secondary",
                  }}
                >
                  {t("hub:downloadError")}
                </Typography>
                <ExpandableDetail text={download.error_message} />
              </Box>
            )}
          </Callout>
          <Box>
            <DashButton
              startIcon={<ReplayRoundedIcon />}
              onClick={onStartDownload}
            >
              {t("hub:retry")}
            </DashButton>
          </Box>
        </Box>
      );
    }
    return (
      <DashButton
        tone="primary"
        startIcon={<AddRoundedIcon />}
        onClick={onStartImport}
      >
        {t("hub:addToDashAI")}
      </DashButton>
    );
  };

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
    ...(status
      ? [
          {
            key: "status",
            label: t("hub:status"),
            value: <HubDownloadStatus status={status} />,
          },
        ]
      : []),
  ];

  return (
    <HubRightBarShell empty={false}>
      <Box>
        <HubItemTitle name={dataset.name} />
        <Box
          data-tour="hub-dataset-add"
          sx={{ mt: 3, display: "flex", flexDirection: "column", gap: 3 }}
        >
          <Box data-tour="hub-dataset-action">{renderAction()}</Box>
        </Box>
        {dataset.url && (
          <Box sx={{ mt: 3 }}>
            <SourceLink href={dataset.url} />
          </Box>
        )}
      </Box>
      {description && (
        <Box component="section">
          <InfoHeading>{t("hub:description")}</InfoHeading>
          <HubDetailText text={description} />
        </Box>
      )}
      <Box component="section">
        <InfoHeading>{t("hub:details")}</InfoHeading>
        <InfoGrid cells={cells} minCellWidth={140} />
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
