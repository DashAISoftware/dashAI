import { Box } from "@mui/material";
import { useTranslation } from "react-i18next";
import TagChipList from "../shared/TagChip";
import { InfoGrid, InfoHeading } from "../models/session/InfoSheet";
import type { Datafile } from "../../api/hub";
import HubDownloadStatus from "./HubDownloadStatus";
import {
  HubDetailText,
  HubItemTitle,
  HubRightBarShell,
  SourceLink,
} from "./HubDatasetRightBar";
import { formatBytes } from "./hubUtils";
import LoadingText from "../shared/LoadingText";

interface HubDatafileRightBarProps {
  datafile: Datafile | null;
  sourceLabel: string;
  loading?: boolean;
}

export default function HubDatafileRightBar({
  datafile,
  sourceLabel,
  loading = false,
}: HubDatafileRightBarProps) {
  const { t } = useTranslation(["hub", "common"]);

  if (!datafile)
    return (
      <HubRightBarShell
        empty
        emptyText={
          loading ? <LoadingText>{t("common:loading")}</LoadingText> : undefined
        }
        dataTour="hub-datafile-info"
      />
    );

  const size = formatBytes(datafile.size_bytes);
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
      value: size ?? t("hub:notAvailable"),
      mono: Boolean(size),
    },
    {
      key: "status",
      label: t("hub:status"),
      value: <HubDownloadStatus status={datafile.status} />,
    },
  ];

  return (
    <HubRightBarShell empty={false} dataTour="hub-datafile-info">
      <Box>
        <HubItemTitle name={datafile.name} />
        {datafile.source_url && (
          <Box sx={{ mt: 3 }}>
            <SourceLink href={datafile.source_url} />
          </Box>
        )}
      </Box>
      {datafile.description && (
        <Box component="section">
          <InfoHeading>{t("hub:description")}</InfoHeading>
          <HubDetailText text={datafile.description} />
        </Box>
      )}
      <Box component="section">
        <InfoHeading>{t("hub:details")}</InfoHeading>
        <InfoGrid cells={cells} minCellWidth={140} />
      </Box>
      {datafile.tags?.length > 0 && (
        <Box component="section">
          <InfoHeading>{t("hub:tags")}</InfoHeading>
          <TagChipList tags={datafile.tags} />
        </Box>
      )}
    </HubRightBarShell>
  );
}
