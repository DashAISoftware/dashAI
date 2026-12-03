import type { ReactNode } from "react";
import { useTheme } from "@mui/material/styles";
import ArticleOutlinedIcon from "@mui/icons-material/ArticleOutlined";
import { useTranslation } from "react-i18next";
import SpecSheet, { type SpecCellData } from "../shared/SpecSheet";
import { formatDate } from "../../pages/results/constants/formatDate";
import { DOCUMENT_STATUS } from "../../hooks/datasets/useDocuments";
import type { IDataDocument } from "../../api/documents";
import type { DataFolder } from "../notebooks/dataTypes/dataModule";

interface DocumentSpecSheetProps {
  document: IDataDocument;
  folders?: DataFolder[];
  status?: ReactNode;
  actions?: ReactNode;
}

export default function DocumentSpecSheet({
  document,
  folders,
  status,
  actions,
}: DocumentSpecSheetProps) {
  const theme = useTheme();
  const { t, i18n } = useTranslation(["datasets"]);
  const numberFormat = new Intl.NumberFormat(i18n.language);
  const finished = document.status === DOCUMENT_STATUS.FINISHED;
  const counts = document.content_counts ?? {};
  const count = (value: number | null | undefined) =>
    finished && value != null ? numberFormat.format(value) : null;
  const folderName = (folders ?? []).find(
    (folder) => folder.id === document.folder_id,
  )?.name;
  const sessions = (document.sessions ?? []).map((session) => session.name);

  const cells: SpecCellData[] = [
    {
      key: "pages",
      label: t("datasets:document.pages"),
      value: count(document.total_pages),
      mono: true,
    },
    {
      key: "text",
      label: t("datasets:document.textCount"),
      value: count(counts.Text ?? 0),
      mono: true,
    },
    {
      key: "images",
      label: t("datasets:document.imageCount"),
      value: count(counts.Image ?? 0),
      mono: true,
    },
    {
      key: "type",
      label: t("datasets:spec.fileType"),
      value: document.file_type ? document.file_type.toUpperCase() : null,
      mono: true,
    },
    {
      key: "loader",
      label: t("datasets:document.loader"),
      value: document.dataloader,
      truncate: true,
    },
    {
      key: "folder",
      label: t("datasets:spec.folder"),
      value: folderName ?? t("datasets:label.noFolder"),
    },
    {
      key: "created",
      label: t("datasets:spec.created"),
      value: document.created ? formatDate(document.created) : null,
    },
    {
      key: "modified",
      label: t("datasets:spec.modified"),
      value: document.last_modified ? formatDate(document.last_modified) : null,
    },
    {
      key: "id",
      label: t("datasets:spec.id"),
      value: `#${document.id}`,
      mono: true,
    },
    {
      key: "sessions",
      label: t("datasets:document.usedBy"),
      value: sessions.length > 0 ? sessions.join(", ") : null,
      truncate: true,
    },
    {
      key: "file",
      label: t("datasets:document.fileName"),
      value: document.file_name,
      mono: true,
      wide: true,
    },
    {
      key: "path",
      label: t("datasets:spec.path"),
      value: document.file_path,
      mono: true,
      wide: true,
    },
  ];

  return (
    <SpecSheet
      title={document.name}
      Icon={ArticleOutlinedIcon}
      iconColor={theme.palette.accent.amber}
      cells={cells}
      status={status}
      actions={actions}
    />
  );
}
