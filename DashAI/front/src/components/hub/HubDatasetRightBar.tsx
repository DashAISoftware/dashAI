import { useEffect, useRef, useState, type ReactNode } from "react";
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
import MarkdownText from "../shared/MarkdownText";
import { InfoGrid, InfoHeading } from "../models/session/InfoSheet";
import type { Datafile, DatasetEntry, DatasetInfo } from "../../api/hub";
import HubDownloadStatus from "./HubDownloadStatus";
import { withHubDatasetInfo } from "./useHubDatasetInfo";
import { formatBytes } from "./hubUtils";

interface HubDatasetRightBarProps {
  dataset: DatasetEntry | null;
  sourceLabel: string;
  info: DatasetInfo | null;
  infoLoading: boolean;
  download: Datafile | null;
  activeTags: string[];
  onTagClick: (tag: string) => void;
  onOpen?: () => void;
}

const COLLAPSED_HEIGHT = 260;

export function HubDetailText({ text }: { text: string }) {
  const { t } = useTranslation(["hub"]);
  const [expanded, setExpanded] = useState(false);
  const [long, setLong] = useState(false);
  const content = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = content.current;
    if (!element) return undefined;
    const observer = new ResizeObserver(() =>
      setLong(element.offsetHeight > COLLAPSED_HEIGHT),
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return (
    <>
      <Box
        sx={{
          overflow: "hidden",
          maxHeight: expanded ? "none" : COLLAPSED_HEIGHT,
          maskImage:
            long && !expanded
              ? "linear-gradient(to bottom, black 75%, transparent)"
              : "none",
        }}
      >
        <Box ref={content} sx={{ display: "flow-root" }}>
          <MarkdownText external compact text={text} />
        </Box>
      </Box>
      {long && (
        <Link
          component="button"
          type="button"
          underline="hover"
          aria-expanded={expanded}
          onClick={() => setExpanded((value) => !value)}
          sx={{ mt: 1, fontSize: "subtitle2.fontSize", fontWeight: 500 }}
        >
          {expanded ? t("hub:showLess") : t("hub:showMore")}
        </Link>
      )}
    </>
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
        fontSize: "subtitle2.fontSize",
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
  emptyText,
  dataTour,
}: {
  children?: ReactNode;
  empty: boolean;
  emptyText?: ReactNode;
  dataTour?: string;
}) {
  const { t } = useTranslation(["hub"]);
  return (
    <DetailsSideBar
      title={t("hub:datasetDetails")}
      emptyText={emptyText ?? t("hub:selectDatasetToPreview")}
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
  activeTags,
  onTagClick,
  onOpen,
}: HubDatasetRightBarProps) {
  const theme = useTheme();
  const { t } = useTranslation(["hub", "common"]);

  if (!dataset) return <HubRightBarShell empty />;

  const {
    description,
    tags,
    size_bytes: sizeBytes,
    license,
    version,
  } = withHubDatasetInfo(dataset, info);
  const sizeLoading = infoLoading && sizeBytes == null;
  const status = download?.status ?? null;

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
      value: sizeLoading ? (
        <LoadingText>{t("common:loading")}</LoadingText>
      ) : (
        (formatBytes(sizeBytes) ?? t("hub:notAvailable"))
      ),
      mono: Boolean(formatBytes(sizeBytes)),
    },
    ...(version
      ? [
          {
            key: "version",
            label: t("hub:version"),
            value: version,
            mono: true,
            truncate: true,
          },
        ]
      : []),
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
          onOpen && (
            <>
              <DashButton
                data-tour="hub-dataset-open"
                tone="secondary"
                startIcon={<ArrowOutwardRoundedIcon />}
                onClick={onOpen}
                sx={{ mt: 3 }}
              >
                {t("hub:openDatafile")}
              </DashButton>
              {dataset.url && (
                <Box sx={{ mt: 3 }}>
                  <SourceLink href={dataset.url} />
                </Box>
              )}
            </>
          )
        }
      />
      {onOpen && (description || infoLoading) && (
        <Box component="section">
          <InfoHeading>{t("hub:description")}</InfoHeading>
          {description ? (
            <HubDetailText key={dataset.id} text={description} />
          ) : (
            <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
              <LoadingText>{t("common:loading")}</LoadingText>
            </Typography>
          )}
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
