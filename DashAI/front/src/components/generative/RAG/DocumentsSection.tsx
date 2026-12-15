import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import { useTranslation } from "react-i18next";
import {
  Box,
  ButtonBase,
  Collapse,
  IconButton,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import LibraryAddIcon from "@mui/icons-material/LibraryAdd";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import RemoveCircleOutlineIcon from "@mui/icons-material/RemoveCircleOutline";
import FolderOutlinedIcon from "@mui/icons-material/FolderOutlined";
import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import KeyboardArrowRightIcon from "@mui/icons-material/KeyboardArrowRight";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import { useSnackbar } from "notistack";
import DeleteConfirmationModal from "../../threeSectionLayout/DeleteConfirmationModal";
import SectionHeader from "../../threeSectionLayout/SectionHeader";
import Callout from "../../shared/Callout";
import LoadingText from "../../shared/LoadingText";
import { TagChip } from "../../shared/TagChip";
import { dashButtonSx } from "../../../styles/dashButton";
import DocumentPreviewModal from "./DocumentPreviewModal";
import AddFromDataDialog from "./AddFromDataDialog";
import RAGDocumentUpload from "./RAGDocumentUpload";
import { getApiErrorMessage } from "../../../utils/apiError";
import { useDatasetsAndNotebooks } from "../../custom/contexts/DatasetsAndNotebooksContext";
import {
  attachSessionDocuments,
  detachSessionDocument,
  listSessionDocuments,
} from "../../../api/rag";
import type { ISessionDocument } from "../../../types/sessionDocument";
import type {
  IRAGDocumentIndexState,
  IRAGIndexStatus,
} from "../../../types/ragConfiguration";
import LoadingMark from "../../shared/logo/LoadingMark";

export interface SessionDocumentRow {
  id: number;
  name: string;
  status: number;
  totalPages: number | null;
  created: string;
  folderId: number | null;
  folderName: string | null;
}

interface DocumentIndexState extends IRAGDocumentIndexState {
  indexing: boolean;
}

interface FolderGroup {
  id: number;
  name: string;
  documents: SessionDocumentRow[];
}

type LoadStatus = "loading" | "ready" | "error";

interface DocumentsSectionProps {
  sessionId: number;
  indexStatus?: IRAGIndexStatus | null;
  onDocumentChange?: () => void;
  searchQuery?: string;
  onCountChange?: (count: number) => void;
}

function toRow(doc: ISessionDocument): SessionDocumentRow {
  return {
    id: doc.id,
    name: doc.name,
    status: doc.status,
    totalPages: doc.total_pages,
    created: doc.created,
    folderId: doc.folder_id ?? null,
    folderName: doc.folder_name ?? null,
  };
}

const byName = (left: { name: string }, right: { name: string }) =>
  left.name.localeCompare(right.name, undefined, {
    numeric: true,
    sensitivity: "base",
  });

function groupDocuments(documents: SessionDocumentRow[]) {
  const loose: SessionDocumentRow[] = [];
  const folders = new Map<string, FolderGroup>();
  documents.forEach((document) => {
    if (document.folderId == null) {
      loose.push(document);
      return;
    }
    const key = String(document.folderId);
    const group = folders.get(key) ?? {
      id: document.folderId,
      name: document.folderName ?? "",
      documents: [],
    };
    group.documents.push(document);
    folders.set(key, group);
  });
  const groups = [...folders.values()]
    .map((group) => ({
      ...group,
      documents: [...group.documents].sort(byName),
    }))
    .sort(byName);
  return { loose: [...loose].sort(byName), groups };
}

interface DocumentRowProps {
  document: SessionDocumentRow;
  indexState?: DocumentIndexState;
  onOpen: () => void;
  onRemove: () => void;
}

function DocumentRow({
  document,
  indexState,
  onOpen,
  onRemove,
}: DocumentRowProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative"]);

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.target !== event.currentTarget) return;
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    onOpen();
  };

  let stateLabel: string | null = null;
  if (indexState?.indexing) stateLabel = t("generative:rag.index.indexing");
  else if (indexState?.indexed)
    stateLabel = t("generative:rag.index.chunkCount", {
      count: indexState.chunks,
    });
  else if (indexState) stateLabel = t("generative:rag.index.notIndexed");

  return (
    <Box
      role="button"
      tabIndex={0}
      title={document.name}
      onClick={onOpen}
      onKeyDown={handleKeyDown}
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 1,
        minHeight: 46,
        mx: 2,
        my: 0.25,
        pl: 3,
        pr: 1,
        py: 1,
        borderRadius: `${theme.layout.radius.surface}px`,
        cursor: "pointer",
        transition: `background-color ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
        "&:hover": { bgcolor: theme.palette.action.hover },
        "&:hover .document-remove, &:focus-within .document-remove": {
          opacity: 1,
        },
        "&:focus-visible": {
          outline: `2px solid ${theme.palette.primary.main}`,
          outlineOffset: -2,
        },
      }}
    >
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Typography noWrap sx={{ fontSize: 13.5, lineHeight: 1.35 }}>
          {document.name}
        </Typography>
        {stateLabel && (
          <Box sx={{ mt: 0.75, display: "flex", minWidth: 0 }}>
            {indexState?.indexing ? (
              <Box
                component="span"
                sx={{
                  display: "inline-flex",
                  alignItems: "center",
                  height: 22,
                  px: 1.75,
                  borderRadius: "6px",
                  border: `1px solid ${alpha(theme.palette.primary.main, 0.4)}`,
                  bgcolor: alpha(theme.palette.primary.main, 0.06),
                  fontFamily: '"Geist Mono", monospace',
                  fontSize: 11,
                  fontWeight: 500,
                  color: "primary.main",
                }}
              >
                <LoadingText>{stateLabel}</LoadingText>
              </Box>
            ) : (
              <TagChip
                label={stateLabel}
                selected={Boolean(indexState?.indexed)}
              />
            )}
          </Box>
        )}
      </Box>
      <Tooltip title={t("generative:documentsBar.detach")}>
        <IconButton
          className="document-remove"
          size="small"
          aria-label={t("generative:documentsBar.detach")}
          onClick={(event) => {
            event.stopPropagation();
            onRemove();
          }}
          sx={{
            color: "text.secondary",
            opacity: { xs: 1, md: 0.55 },
            "&:hover": { color: "error.main" },
          }}
        >
          <RemoveCircleOutlineIcon sx={{ fontSize: 18 }} />
        </IconButton>
      </Tooltip>
    </Box>
  );
}

export default function DocumentsSection({
  sessionId,
  indexStatus,
  onDocumentChange,
  searchQuery = "",
  onCountChange,
}: DocumentsSectionProps) {
  const { t } = useTranslation(["generative", "common"]);
  const theme = useTheme();
  const { enqueueSnackbar } = useSnackbar();
  const { fetchFolders } = (useDatasetsAndNotebooks() ?? {}) as {
    fetchFolders?: () => Promise<unknown>;
  };

  const [documents, setDocuments] = useState<SessionDocumentRow[]>([]);
  const [status, setStatus] = useState<LoadStatus>("loading");
  const [pickerOpen, setPickerOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [previewDoc, setPreviewDoc] = useState<SessionDocumentRow | null>(null);
  const [pendingDetach, setPendingDetach] = useState<SessionDocumentRow | null>(
    null,
  );
  const [collapsedFolders, setCollapsedFolders] = useState<Set<number>>(
    () => new Set(),
  );
  const requestIdRef = useRef(0);

  const indexStateByDocument = useMemo(() => {
    const indexing = indexStatus?.status === "indexing";
    const map: Record<number, DocumentIndexState> = {};
    (indexStatus?.documents ?? []).forEach((entry) => {
      map[entry.document_id] = { ...entry, indexing };
    });
    return map;
  }, [indexStatus]);

  const fetchDocuments = useCallback(async () => {
    if (!sessionId) return;
    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    setStatus("loading");
    try {
      const data = await listSessionDocuments(sessionId);
      if (requestId !== requestIdRef.current) return;
      setDocuments(data.map(toRow));
      setStatus("ready");
    } catch (error) {
      if (requestId !== requestIdRef.current) return;
      console.error("Failed to fetch documents:", error);
      setStatus("error");
    }
  }, [sessionId]);

  useEffect(() => {
    setDocuments([]);
    fetchDocuments();
  }, [fetchDocuments]);

  useEffect(() => {
    onCountChange?.(documents.length);
  }, [documents.length, onCountChange]);

  const attachedIds = useMemo(
    () => new Set(documents.map((doc) => doc.id)),
    [documents],
  );

  const query = searchQuery.trim().toLowerCase();
  const filteredDocuments = useMemo(
    () =>
      query
        ? documents.filter((doc) => doc.name.toLowerCase().includes(query))
        : documents,
    [documents, query],
  );
  const { loose, groups } = useMemo(
    () => groupDocuments(filteredDocuments),
    [filteredDocuments],
  );

  const handleAttach = useCallback(
    async (documentIds: number[]) => {
      if (documentIds.length === 0) return true;
      try {
        const data = await attachSessionDocuments(sessionId, documentIds);
        setDocuments(data.map(toRow));
        setStatus("ready");
        enqueueSnackbar(
          t("generative:documentsBar.attached", { count: documentIds.length }),
          { variant: "success" },
        );
        onDocumentChange?.();
        return true;
      } catch (error) {
        console.error("Failed to attach documents:", error);
        enqueueSnackbar(
          getApiErrorMessage(error, t("generative:documentsBar.failedAttach")),
          { variant: "error" },
        );
        return false;
      } finally {
        await Promise.resolve(fetchFolders?.()).catch(() => undefined);
      }
    },
    [sessionId, enqueueSnackbar, t, onDocumentChange, fetchFolders],
  );

  const handleConfirmDetach = async () => {
    const doc = pendingDetach;
    setPendingDetach(null);
    if (!doc) return;
    try {
      await detachSessionDocument(sessionId, doc.id);
      setDocuments((previous) => previous.filter((row) => row.id !== doc.id));
      enqueueSnackbar(
        t("generative:documentsBar.detached", { file: doc.name }),
        { variant: "success" },
      );
      onDocumentChange?.();
    } catch (error) {
      console.error("Failed to detach document:", error);
      enqueueSnackbar(
        getApiErrorMessage(error, t("generative:documentsBar.failedDetach")),
        { variant: "error" },
      );
    }
  };

  const toggleFolder = (folderId: number) =>
    setCollapsedFolders((previous) => {
      const next = new Set(previous);
      if (next.has(folderId)) next.delete(folderId);
      else next.add(folderId);
      return next;
    });

  const renderRows = (rows: SessionDocumentRow[]) =>
    rows.map((document) => (
      <DocumentRow
        key={document.id}
        document={document}
        indexState={indexStateByDocument[document.id]}
        onOpen={() => setPreviewDoc(document)}
        onRemove={() => setPendingDetach(document)}
      />
    ));

  const headerAction = (
    label: string,
    Icon: typeof LibraryAddIcon,
    onClick: () => void,
  ) => (
    <Tooltip title={label}>
      <IconButton
        size="small"
        aria-label={label}
        onClick={onClick}
        sx={{ color: "text.secondary" }}
      >
        <Icon sx={{ fontSize: 18 }} />
      </IconButton>
    </Tooltip>
  );

  const renderBody = () => {
    if (status === "loading")
      return (
        <Box
          role="status"
          sx={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: 2,
            py: 4,
            color: "text.secondary",
          }}
        >
          <LoadingMark />
          <Typography sx={{ fontSize: 13 }}>
            <LoadingText>{t("common:loading")}</LoadingText>
          </Typography>
        </Box>
      );
    if (status === "error")
      return (
        <Box sx={{ px: 2, py: 1 }}>
          <Callout
            tone={theme.palette.error.main}
            Icon={ErrorOutlineIcon}
            title={t("generative:documentsBar.failedFetch")}
          >
            <Box
              component="button"
              type="button"
              onClick={fetchDocuments}
              sx={[dashButtonSx(theme, "text"), { mt: 1, ml: -0.75 }]}
            >
              {t("generative:documentsBar.retry")}
            </Box>
          </Callout>
        </Box>
      );
    if (filteredDocuments.length === 0)
      return (
        <Box
          sx={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 1.5,
            px: 3,
            py: 3,
            textAlign: "center",
          }}
        >
          <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>
            {query
              ? t("generative:documentsBar.noDocumentsFound")
              : t("generative:documentsBar.noDocumentsInSession")}
          </Typography>
          {!query && (
            <Box
              sx={{
                display: "flex",
                flexWrap: "wrap",
                justifyContent: "center",
                gap: 1,
              }}
            >
              <Box
                component="button"
                type="button"
                onClick={() => setPickerOpen(true)}
                sx={dashButtonSx(theme, "text")}
              >
                <LibraryAddIcon />
                {t("generative:documentsBar.addFromData")}
              </Box>
              <Box
                component="button"
                type="button"
                onClick={() => setUploadOpen(true)}
                sx={dashButtonSx(theme, "text")}
              >
                <UploadFileIcon />
                {t("generative:documentsBar.uploadToData")}
              </Box>
            </Box>
          )}
        </Box>
      );
    return (
      <>
        {renderRows(loose)}
        {groups.map((group) => {
          const open = Boolean(query) || !collapsedFolders.has(group.id);
          const folderLabel =
            group.name || t("generative:documentsBar.untitledFolder");
          return (
            <Box key={group.id} sx={{ mb: 0.5 }}>
              <ButtonBase
                onClick={() => toggleFolder(group.id)}
                disabled={Boolean(query)}
                aria-expanded={open}
                aria-label={
                  open
                    ? t("generative:documentsBar.collapseFolder", {
                        name: folderLabel,
                      })
                    : t("generative:documentsBar.expandFolder", {
                        name: folderLabel,
                      })
                }
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 1.5,
                  width: "100%",
                  minHeight: 34,
                  px: 2.5,
                  borderRadius: `${theme.layout.radius.control}px`,
                  textAlign: "left",
                  color: "text.primary",
                  "&:hover": { bgcolor: theme.palette.ui.hover },
                  "&.Mui-disabled": { color: "text.primary" },
                  "&.Mui-focusVisible": {
                    outline: `2px solid ${theme.palette.primary.main}`,
                    outlineOffset: -2,
                  },
                }}
              >
                {open ? (
                  <KeyboardArrowDownIcon
                    sx={{ fontSize: 18, color: "text.secondary" }}
                  />
                ) : (
                  <KeyboardArrowRightIcon
                    sx={{ fontSize: 18, color: "text.secondary" }}
                  />
                )}
                <FolderOutlinedIcon
                  sx={{ fontSize: 16, color: "text.secondary" }}
                />
                <Typography
                  noWrap
                  title={folderLabel}
                  sx={{ flex: 1, minWidth: 0, fontSize: 13, fontWeight: 600 }}
                >
                  {folderLabel}
                </Typography>
                <Typography
                  component="span"
                  title={t("generative:documentsBar.folderDocumentCount", {
                    count: group.documents.length,
                  })}
                  sx={{
                    fontFamily: '"Geist Mono", monospace',
                    fontSize: 11,
                    fontWeight: 500,
                    color: "text.secondary",
                    pr: 1,
                  }}
                >
                  {group.documents.length}
                </Typography>
              </ButtonBase>
              <Collapse in={open} timeout="auto" unmountOnExit>
                <Box sx={{ pl: 2.5 }}>{renderRows(group.documents)}</Box>
              </Collapse>
            </Box>
          );
        })}
      </>
    );
  };

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        flex: 1,
        minHeight: 0,
        width: "100%",
        overflow: "hidden",
        pt: 2,
        pb: 1,
      }}
    >
      <SectionHeader
        label={t("generative:documentsBar.title")}
        count={documents.length}
        tone={theme.palette.primary.main}
        actions={
          <>
            {headerAction(
              t("generative:documentsBar.addFromData"),
              LibraryAddIcon,
              () => setPickerOpen(true),
            )}
            {headerAction(
              t("generative:documentsBar.uploadToData"),
              UploadFileIcon,
              () => setUploadOpen(true),
            )}
          </>
        }
      />
      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          overflowX: "hidden",
          overscrollBehavior: "contain",
          px: 1,
        }}
      >
        {renderBody()}
      </Box>

      {pickerOpen && (
        <AddFromDataDialog
          open
          onClose={() => setPickerOpen(false)}
          attachedIds={attachedIds}
          onConfirm={handleAttach}
        />
      )}

      <RAGDocumentUpload
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onReady={handleAttach}
      />

      <DocumentPreviewModal
        open={previewDoc !== null}
        onClose={() => setPreviewDoc(null)}
        document={previewDoc}
      />

      <DeleteConfirmationModal
        open={pendingDetach !== null}
        onClose={() => setPendingDetach(null)}
        onConfirm={handleConfirmDetach}
        content={pendingDetach?.name}
        warning={t("generative:documentsBar.detachWarning")}
      />
    </Box>
  );
}
