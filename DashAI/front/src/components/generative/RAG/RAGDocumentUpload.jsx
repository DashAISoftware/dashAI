import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import PropTypes from "prop-types";
import { useTranslation } from "react-i18next";
import DashButton from "../../shared/DashButton";
import { Alert, Box, Typography, useMediaQuery } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import ReplayRoundedIcon from "@mui/icons-material/ReplayRounded";
import Callout from "../../shared/Callout";
import RAGAdvancedDialog from "../../shared/RAGAdvancedDialog";
import { getComponents } from "../../../api/component";
import { loadsDataKind } from "../../../utils/dataKinds";
import DocumentSourcePicker from "./upload/DocumentSourcePicker";
import DocumentPipelineEditor from "./upload/DocumentPipelineEditor";
import ExtensionParserConfig from "./upload/ExtensionParserConfig";
import UploadProgressPanel from "./upload/UploadProgressPanel";
import LargeSelectionDialog from "./upload/LargeSelectionDialog";
import CloseUploadConfirmDialog from "./upload/CloseUploadConfirmDialog";
import DocumentSourcePreviewDialog from "./DocumentSourcePreviewDialog";
import useDocumentUpload from "./upload/useDocumentUpload";
import {
  getFileExtension,
  getRootFolderName,
  groupByExtension,
} from "./upload/fileSelection";
import {
  ATTACH_CLOSE_TIMEOUT_MS,
  CONVERTERS_STATUS,
  DOCUMENT_CONTENT_TYPES,
  LOADERS_STATUS,
  documentConverterTypes,
  SKIP_REASON,
  UPLOAD_MODE,
  UPLOAD_PHASE,
  UPLOAD_WARNING_THRESHOLD,
} from "./upload/uploadConstants";
import LoadingText from "../../shared/LoadingText";

/**
 * @param {object} loader - A DataLoader component.
 * @param {string} extension - A file extension, including the dot.
 * @returns {boolean} Whether that loader can parse the extension.
 */
function supportsExtension(loader, extension) {
  return (loader?.metadata?.supported_extensions ?? []).includes(extension);
}

/**
 * @param {object} converter - A document converter component.
 * @returns {boolean} Whether it can process at least one document content type,
 *   or declares no restriction at all.
 */
function supportsDocumentContent(converter) {
  const types =
    converter?.metadata?.document_allowed_types ??
    converter?.metadata?.allowed_types;
  if (!Array.isArray(types) || types.length === 0) return true;
  return types.some((type) => DOCUMENT_CONTENT_TYPES.includes(type));
}

/**
 * Upload dialog for RAG documents.
 *
 * Lets the user upload one folder or several loose files in a single pass. The
 * dialog only collects the selection, one parser per extension and its
 * parameters; the actual batch creation, per-file jobs and the single attach at
 * the end live in `useDocumentUpload`.
 *
 * @param {object}   props
 * @param {boolean}  props.open - Whether the dialog is open.
 * @param {Function} props.onClose - Called when the dialog asks to close.
 * @param {Function} props.onReady - Attaches finished ids; returns false when
 *   the attach failed.
 * @returns {JSX.Element}
 */
export default function RAGDocumentUpload({ open, onClose, onReady }) {
  const { t } = useTranslation(["generative", "common"]);
  const theme = useTheme();
  const reduceMotion = useMediaQuery("(prefers-reduced-motion: reduce)");

  const [mode, setMode] = useState(UPLOAD_MODE.FILE);
  const [entries, setEntries] = useState([]);
  const [skipped, setSkipped] = useState([]);
  const [folderName, setFolderName] = useState("");
  const [folderNameTouched, setFolderNameTouched] = useState(false);
  const [loaders, setLoaders] = useState([]);
  const [loadersStatus, setLoadersStatus] = useState(LOADERS_STATUS.LOADING);
  const [converters, setConverters] = useState([]);
  const [convertersStatus, setConvertersStatus] = useState(
    CONVERTERS_STATUS.LOADING,
  );
  const [pipelineSteps, setPipelineSteps] = useState([]);
  const [pipelineFormErrors, setPipelineFormErrors] = useState({});
  const [pipelineMissingDownloads, setPipelineMissingDownloads] = useState({});
  const [pipelineGuardError, setPipelineGuardError] = useState(null);
  const [selectedByExtension, setSelectedByExtension] = useState({});
  const [formErrors, setFormErrors] = useState({});
  const [missingDownloads, setMissingDownloads] = useState({});
  const [confirmLargeOpen, setConfirmLargeOpen] = useState(false);
  const [closeConfirmOpen, setCloseConfirmOpen] = useState(false);
  const [previewDocument, setPreviewDocument] = useState(null);
  const formRefs = useRef({});
  const pipelineFormRefs = useRef(new Map());
  const stepKeyRef = useRef(0);
  const loadersRequestRef = useRef(0);
  const convertersRequestRef = useRef(0);
  const lastRootRef = useRef("");
  const mountedRef = useRef(true);
  const progressTitleRef = useRef(null);
  const upload = useDocumentUpload({ onReady });
  const { reset: resetUpload } = upload;

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadLoaders = useCallback(async () => {
    const requestId = loadersRequestRef.current + 1;
    loadersRequestRef.current = requestId;
    setLoadersStatus(LOADERS_STATUS.LOADING);
    setLoaders([]);
    try {
      const list = await getComponents({ selectTypes: ["DataLoader"] });
      if (!mountedRef.current || loadersRequestRef.current !== requestId)
        return;
      setLoaders(
        list.filter((component) => loadsDataKind(component, "document")),
      );
      setLoadersStatus(LOADERS_STATUS.READY);
    } catch {
      if (!mountedRef.current || loadersRequestRef.current !== requestId)
        return;
      setLoaders([]);
      setLoadersStatus(LOADERS_STATUS.ERROR);
    }
  }, []);

  const loadConverters = useCallback(async () => {
    const requestId = convertersRequestRef.current + 1;
    convertersRequestRef.current = requestId;
    setConvertersStatus(CONVERTERS_STATUS.LOADING);
    setConverters([]);
    try {
      const list = await getComponents({
        selectTypes: ["Converter"],
        dataKind: "document",
      });
      if (!mountedRef.current || convertersRequestRef.current !== requestId)
        return;
      const available = list
        .filter((component) => component?.metadata?.supervised !== true)
        .filter(supportsDocumentContent);
      setConverters(available);
      const availableNames = new Set(
        available.map((converter) => converter.name),
      );
      setPipelineSteps((previous) =>
        previous.filter((step) => availableNames.has(step.name)),
      );
      setConvertersStatus(CONVERTERS_STATUS.READY);
    } catch {
      if (!mountedRef.current || convertersRequestRef.current !== requestId)
        return;
      setConverters([]);
      setConvertersStatus(CONVERTERS_STATUS.ERROR);
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    setMode(UPLOAD_MODE.FILE);
    setEntries([]);
    setSkipped([]);
    setFolderName("");
    setFolderNameTouched(false);
    setSelectedByExtension({});
    setFormErrors({});
    setMissingDownloads({});
    setPipelineSteps([]);
    setPipelineFormErrors({});
    setPipelineMissingDownloads({});
    setPipelineGuardError(null);
    setConfirmLargeOpen(false);
    setCloseConfirmOpen(false);
    setLoaders([]);
    setConverters([]);
    lastRootRef.current = "";
    formRefs.current = {};
    pipelineFormRefs.current.clear();
    stepKeyRef.current = 0;
    resetUpload();
    loadLoaders();
    loadConverters();
  }, [open, resetUpload, loadLoaders, loadConverters]);

  useEffect(() => {
    if (upload.phase === UPLOAD_PHASE.UPLOADING) {
      progressTitleRef.current?.focus();
    }
  }, [upload.phase]);

  const loadersReady = loadersStatus === LOADERS_STATUS.READY;

  // A file whose extension no parser supports never reaches the batch: it is
  // reported as skipped instead of blocking the rest of the selection. While
  // the loaders are loading or failed nothing is classified as unsupported.
  const supportedEntries = useMemo(() => {
    if (!loadersReady) return entries;
    return entries.filter((entry) =>
      loaders.some((loader) =>
        supportsExtension(loader, getFileExtension(entry.file.name)),
      ),
    );
  }, [entries, loaders, loadersReady]);

  const unsupportedSkipped = useMemo(() => {
    if (!loadersReady) return [];
    return entries
      .filter(
        (entry) =>
          !loaders.some((loader) =>
            supportsExtension(loader, getFileExtension(entry.file.name)),
          ),
      )
      .map((entry) => ({
        relativePath: entry.relativePath,
        reason: SKIP_REASON.UNSUPPORTED,
      }));
  }, [entries, loaders, loadersReady]);

  const allSkipped = useMemo(
    () => [...skipped, ...unsupportedSkipped],
    [skipped, unsupportedSkipped],
  );

  const groupsByExtension = useMemo(
    () => groupByExtension(supportedEntries),
    [supportedEntries],
  );
  const extensions = useMemo(
    () => Object.keys(groupsByExtension).sort(),
    [groupsByExtension],
  );
  const selectionRoot = useMemo(
    () => getRootFolderName(supportedEntries),
    [supportedEntries],
  );

  // Every extension present in the selection gets a compatible parser, keeping
  // the user's choice when it is still valid.
  useEffect(() => {
    if (!loadersReady) return;
    setSelectedByExtension((previous) => {
      const next = {};
      let changed = false;
      for (const extension of extensions) {
        const compatible = loaders.filter((loader) =>
          supportsExtension(loader, extension),
        );
        const current = previous[extension];
        const resolved = compatible.some((loader) => loader.name === current)
          ? current
          : (compatible[0]?.name ?? null);
        next[extension] = resolved;
        if (resolved !== current) changed = true;
      }
      if (
        !changed &&
        Object.keys(previous).length === Object.keys(next).length
      ) {
        return previous;
      }
      return next;
    });
  }, [extensions, loaders, loadersReady]);

  // Folders picked through either input or a drop already carry a root name;
  // follow it while the value still is the previous root, and keep a name the
  // user typed themselves even when a new selection arrives.
  useEffect(() => {
    const previousRoot = lastRootRef.current;
    lastRootRef.current = selectionRoot;
    if (mode !== UPLOAD_MODE.FOLDER) return;
    if (folderNameTouched && folderName !== previousRoot) return;
    if (folderName === selectionRoot) return;
    setFolderName(selectionRoot);
    setFolderNameTouched(false);
  }, [selectionRoot, mode]);

  const registerFormRef = useCallback((loaderName, ref) => {
    formRefs.current[loaderName] = ref;
  }, []);

  const handleFormErrorChange = useCallback((loaderName, hasError) => {
    setFormErrors((previous) =>
      previous[loaderName] === hasError
        ? previous
        : { ...previous, [loaderName]: hasError },
    );
  }, []);

  const handleDownloadGateChange = useCallback((loaderName, missing) => {
    setMissingDownloads((previous) =>
      previous[loaderName] === missing
        ? previous
        : { ...previous, [loaderName]: missing },
    );
  }, []);

  const registerPipelineFormRef = useCallback((key, ref) => {
    if (ref) pipelineFormRefs.current.set(key, ref);
    else pipelineFormRefs.current.delete(key);
  }, []);

  const handlePipelineFormErrorChange = useCallback((key, hasError) => {
    setPipelineFormErrors((previous) =>
      previous[key] === hasError ? previous : { ...previous, [key]: hasError },
    );
  }, []);

  const handlePipelineDownloadGateChange = useCallback((key, missing) => {
    setPipelineMissingDownloads((previous) =>
      previous[key] === missing ? previous : { ...previous, [key]: missing },
    );
  }, []);

  const handleParserValuesChange = useCallback(() => {
    // Any parser edit may fix the guard, so retire the old message. Returning
    // the same state when there is no message keeps this off the render path.
    setPipelineGuardError((previous) => (previous ? null : previous));
  }, []);

  const handleAddPipelineStep = useCallback((converterName) => {
    const key = `${converterName}-${stepKeyRef.current}`;
    stepKeyRef.current += 1;
    setPipelineSteps((previous) => [...previous, { key, name: converterName }]);
  }, []);

  const handleRemovePipelineStep = useCallback((key) => {
    pipelineFormRefs.current.delete(key);
    setPipelineSteps((previous) => previous.filter((step) => step.key !== key));
  }, []);

  const handleMovePipelineStep = useCallback((key, direction) => {
    setPipelineSteps((previous) => {
      const index = previous.findIndex((step) => step.key === key);
      if (index === -1) return previous;
      const target = index + direction;
      if (target < 0 || target >= previous.length) return previous;
      const next = [...previous];
      const [step] = next.splice(index, 1);
      next.splice(target, 0, step);
      return next;
    });
  }, []);

  const handleSelectLoader = useCallback((extension, loaderName) => {
    setSelectedByExtension((previous) => ({
      ...previous,
      [extension]: loaderName,
    }));
  }, []);

  const handleSelectionChange = useCallback((selection) => {
    setEntries(selection.accepted);
    setSkipped(selection.skipped);
    setMode((previous) =>
      selection.hasDirectory ? UPLOAD_MODE.FOLDER : previous,
    );
  }, []);

  const handleModeChange = useCallback((nextMode) => {
    setMode(nextMode);
  }, []);

  const handleFolderNameChange = useCallback((value) => {
    setFolderName(value);
    setFolderNameTouched(true);
  }, []);

  const selectedLoaders = useMemo(() => {
    const names = new Set(Object.values(selectedByExtension).filter(Boolean));
    return loaders.filter((loader) => names.has(loader.name));
  }, [loaders, selectedByExtension]);

  const missingParser = extensions.some(
    (extension) => !selectedByExtension[extension],
  );
  const formHasErrors = selectedLoaders.some((loader) =>
    Boolean(formErrors[loader.name]),
  );
  const downloadMissing = selectedLoaders.some((loader) =>
    Boolean(missingDownloads[loader.name]),
  );
  const pipelineFormHasErrors = pipelineSteps.some((step) =>
    Boolean(pipelineFormErrors[step.key]),
  );
  const pipelineDownloadMissing = pipelineSteps.some((step) =>
    Boolean(pipelineMissingDownloads[step.key]),
  );
  // A failed converter fetch hides the step cards, so submitting them would
  // send converters the dialog can no longer configure.
  const pipelineConvertersUnavailable =
    pipelineSteps.length > 0 && convertersStatus !== CONVERTERS_STATUS.READY;
  const folderNameInvalid = mode === UPLOAD_MODE.FOLDER && !folderName.trim();
  const uploadLocked =
    upload.phase === UPLOAD_PHASE.UPLOADING ||
    upload.phase === UPLOAD_PHASE.PROCESSING;
  const isDone = upload.phase === UPLOAD_PHASE.DONE;
  const canUpload =
    loadersReady &&
    supportedEntries.length > 0 &&
    extensions.length > 0 &&
    !missingParser &&
    !formHasErrors &&
    !downloadMissing &&
    !pipelineFormHasErrors &&
    !pipelineDownloadMissing &&
    !pipelineConvertersUnavailable &&
    !folderNameInvalid &&
    !upload.busy;

  /**
   * Collects the parser and parameters of every extension.
   *
   * @returns {Record<string, {loaderName: string, params: object}>} The map
   *   the upload hook needs to build the batch.
   */
  const buildParsers = () => {
    const parsers = {};
    for (const extension of extensions) {
      const loaderName = selectedByExtension[extension];
      const formRef = formRefs.current[loaderName];
      parsers[extension] = {
        loaderName,
        params: formRef?.current?.values ?? {},
      };
    }
    return parsers;
  };

  /**
   * Collects the ordered converter pipeline from the step forms.
   *
   * @returns {Array<{converter: string, params: object}>} The steps the upload
   *   hook forwards to the batch request.
   */
  const buildPipeline = () =>
    pipelineSteps
      .filter(({ name }) =>
        converters.some((converter) => converter.name === name),
      )
      .map(({ key, name }) => ({
        converter: name,
        params: pipelineFormRefs.current.get(key)?.current?.values ?? {},
      }));

  /**
   * Refuse a batch where an image converter is configured but a selected
   * parser explicitly turns image extraction off. Those documents would parse
   * with no Image items and the converter would silently skip them, leaving
   * the user with empty documents.
   *
   * @returns {string|null} The blocking message, or null when the batch is safe.
   */
  const imageParserError = () => {
    const hasImageStep = pipelineSteps.some((step) => {
      const converter = converters.find((item) => item.name === step.name);
      return converter && documentConverterTypes(converter).includes("Image");
    });
    if (!hasImageStep) return null;
    const parsers = buildParsers();
    const blocked = [];
    for (const extension of extensions) {
      const parser = parsers[extension];
      if (!parser) continue;
      const loader = loaders.find((item) => item.name === parser.loaderName);
      const extractImages =
        parser.params?.extract_images ??
        loader?.schema?.properties?.extract_images?.placeholder;
      if (extractImages === false) blocked.push(extension);
    }
    if (blocked.length === 0) return null;
    return t("generative:documentUpload.pipelineImageParserMismatch", {
      extensions: blocked.join(", "),
    });
  };

  const handleClose = () => {
    if (uploadLocked) {
      setCloseConfirmOpen(true);
      return;
    }
    upload.reset();
    onClose();
  };

  const handleConfirmClose = async () => {
    setCloseConfirmOpen(false);
    await Promise.race([
      upload.attachReadyNow(),
      new Promise((resolve) => setTimeout(resolve, ATTACH_CLOSE_TIMEOUT_MS)),
    ]);
    upload.abort();
    upload.reset();
    onClose();
  };

  const startUpload = async () => {
    setConfirmLargeOpen(false);
    if (!canUpload) return;
    const guardError = imageParserError();
    if (guardError) {
      setPipelineGuardError(guardError);
      return;
    }
    setPipelineGuardError(null);
    await upload.start({
      mode,
      folderName,
      entries: supportedEntries,
      skipped: allSkipped,
      parsers: buildParsers(),
      pipeline: buildPipeline(),
    });
  };

  const handleUpload = () => {
    if (!canUpload) return;
    if (supportedEntries.length > UPLOAD_WARNING_THRESHOLD) {
      setConfirmLargeOpen(true);
      return;
    }
    startUpload();
  };

  return (
    <>
      <RAGAdvancedDialog
        open={open}
        onClose={handleClose}
        title={t("generative:documentsBar.uploadTitle")}
        maxWidth={false}
        minHeight={0}
        paperSx={{
          height: "90vh",
          maxWidth: "min(1680px, 95vw)",
          bgcolor: "background.paper",
          backgroundImage: "none",
        }}
        contentSx={{ p: 0, display: "flex", minHeight: 0, overflow: "hidden" }}
        actions={
          <>
            <DashButton onClick={handleClose}>
              {isDone ? t("common:close") : t("common:cancel")}
            </DashButton>
            {!isDone && (
              <DashButton
                tone="primary"
                loading={upload.busy && !reduceMotion}
                disabled={!canUpload}
                onClick={handleUpload}
              >
                {t("generative:documentsBar.upload")}
              </DashButton>
            )}
          </>
        }
      >
        {upload.phase === UPLOAD_PHASE.SELECTING ? (
          <Box
            sx={{
              display: "flex",
              flex: 1,
              minHeight: 0,
              minWidth: 0,
              flexDirection: { xs: "column", md: "row" },
            }}
          >
            <Box
              sx={{
                flex: 3,
                minWidth: 0,
                minHeight: 0,
                display: "flex",
                flexDirection: "column",
                p: 2,
              }}
            >
              <DocumentSourcePicker
                mode={mode}
                onModeChange={handleModeChange}
                entries={supportedEntries}
                skipped={allSkipped}
                onSelectionChange={handleSelectionChange}
                folderName={folderName}
                onFolderNameChange={handleFolderNameChange}
                folderNameError={
                  folderNameInvalid && supportedEntries.length > 0
                }
                disabled={upload.busy}
              />
            </Box>
            <Box
              sx={{
                flex: 2,
                minWidth: 0,
                minHeight: 0,
                display: "flex",
                flexDirection: "column",
                gap: 2,
                overflowY: "auto",
                overscrollBehavior: "contain",
                borderLeft: {
                  xs: 0,
                  md: `1px solid ${theme.palette.divider}`,
                },
                borderTop: {
                  xs: `1px solid ${theme.palette.divider}`,
                  md: 0,
                },
                p: 2,
              }}
            >
              {pipelineGuardError && (
                <Alert severity="error">{pipelineGuardError}</Alert>
              )}
              {loadersStatus === LOADERS_STATUS.ERROR ? (
                <Callout
                  tone={theme.palette.error.main}
                  Icon={ErrorOutlineRoundedIcon}
                  title={t("generative:documentUpload.loadersFailed")}
                  action={
                    <DashButton
                      startIcon={<ReplayRoundedIcon />}
                      onClick={loadLoaders}
                    >
                      {t("generative:documentUpload.retryLoaders")}
                    </DashButton>
                  }
                />
              ) : loadersStatus === LOADERS_STATUS.LOADING ? (
                <Box
                  sx={{
                    py: 2,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    color: "text.secondary",
                  }}
                >
                  <Typography variant="body2">
                    <LoadingText>
                      {t("generative:rag.common.loading")}
                    </LoadingText>
                  </Typography>
                </Box>
              ) : supportedEntries.length === 0 ? (
                <Box
                  sx={{
                    py: 2,
                    textAlign: "center",
                    color: "text.secondary",
                  }}
                >
                  <Typography variant="body2">
                    {t("generative:documentUpload.selectFilesToConfigure")}
                  </Typography>
                </Box>
              ) : (
                <ExtensionParserConfig
                  extensions={extensions}
                  groupsByExtension={groupsByExtension}
                  loaders={loaders}
                  selectedByExtension={selectedByExtension}
                  onSelectLoader={handleSelectLoader}
                  registerFormRef={registerFormRef}
                  onFormErrorChange={handleFormErrorChange}
                  onDownloadGateChange={handleDownloadGateChange}
                  onValuesChange={handleParserValuesChange}
                  disabled={upload.busy}
                />
              )}
              <DocumentPipelineEditor
                converters={converters}
                status={convertersStatus}
                steps={pipelineSteps}
                onAdd={handleAddPipelineStep}
                onRemove={handleRemovePipelineStep}
                onMoveUp={(key) => handleMovePipelineStep(key, -1)}
                onMoveDown={(key) => handleMovePipelineStep(key, 1)}
                registerFormRef={registerPipelineFormRef}
                onFormErrorChange={handlePipelineFormErrorChange}
                onDownloadGateChange={handlePipelineDownloadGateChange}
                onRetry={loadConverters}
                disabled={upload.busy}
              />
            </Box>
          </Box>
        ) : (
          <Box
            sx={{
              flex: 1,
              minHeight: 0,
              display: "flex",
              p: 2,
              minWidth: 0,
            }}
          >
            <UploadProgressPanel
              phase={upload.phase}
              progress={upload.progress}
              failures={upload.failures}
              skipped={upload.skipped}
              attach={upload.attach}
              requestedFolderName={folderName}
              resolvedFolderName={upload.resolvedFolderName}
              renamedCount={upload.renamedCount}
              onRetryAttach={upload.retryAttach}
              onPreviewDocument={setPreviewDocument}
              titleRef={progressTitleRef}
            />
          </Box>
        )}

        <LargeSelectionDialog
          open={confirmLargeOpen}
          count={supportedEntries.length}
          onCancel={() => setConfirmLargeOpen(false)}
          onConfirm={startUpload}
        />

        <CloseUploadConfirmDialog
          open={closeConfirmOpen}
          onCancel={() => setCloseConfirmOpen(false)}
          onConfirm={handleConfirmClose}
        />
      </RAGAdvancedDialog>
      <DocumentSourcePreviewDialog
        open={previewDocument != null}
        onClose={() => setPreviewDocument(null)}
        document={previewDocument}
      />
    </>
  );
}

RAGDocumentUpload.propTypes = {
  open: PropTypes.bool.isRequired,
  onClose: PropTypes.func.isRequired,
  onReady: PropTypes.func.isRequired,
};
