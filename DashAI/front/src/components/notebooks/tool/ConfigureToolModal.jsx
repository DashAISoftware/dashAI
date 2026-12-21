import { useState, useCallback } from "react";
import {
  Box,
  Typography,
  Dialog,
  IconButton,
  Stepper,
  Step,
  StepLabel,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { Close } from "@mui/icons-material";
import TableChartIcon from "@mui/icons-material/TableChart";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";

import DatasetTable from "../dataset/DatasetTable";
import { getTableRows, getTableRowsFiltered } from "../../../api/datasets";
import { notebookTable, tableOf } from "../../../utils/tableSource";
import { useTranslation } from "react-i18next";
import { useExplorersAndConverters } from "../context/ExplorersAndConvertersContext";
import DocumentComposition from "../documentNotebook/DocumentComposition";
import { isDocumentNotebook } from "../notebookColumns";
import ToolImage from "./ToolImage";
import { hasScopeStep } from "../../../utils/columnEligibility";

export default function ConfigureToolModal({
  tool,
  open,
  handleClose,
  notebook,
  FormSection,
}) {
  const theme = useTheme();
  const { t } = useTranslation(["datasets", "common"]);
  // A tool that takes no scope starts on its parameters, step 1: the form
  // sections number their steps 0, scope, and 1, parameters, either way.
  const withScope = hasScopeStep(tool?.metadata);
  const firstStep = withScope ? 0 : 1;
  const [step, setStep] = useState(firstStep);
  const [imageOpen, setImageOpen] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const { columnTypes } = useExplorersAndConverters();
  const table = notebookTable(notebook);
  const tableKind = table?.source;
  const tableId = table?.id;

  const fetchDatasetPage = useCallback(
    async (page, pageSize, filterModel, sortModel) => {
      const hasFilters =
        filterModel?.items?.length > 0 || (sortModel && sortModel.length > 0);
      const source = tableOf(tableKind, tableId);
      const data = hasFilters
        ? await getTableRowsFiltered(
            source,
            page,
            pageSize,
            filterModel,
            sortModel,
          )
        : await getTableRows(source, page, pageSize);
      return { rows: data.rows ?? [], total: data.total ?? 0 };
    },
    [tableKind, tableId],
  );

  // Going back before the first step, as the parameters' cancel does when
  // there is no scope step, closes the dialog.
  const goToStep = (next) => {
    const target = typeof next === "function" ? next(step) : next;
    if (target < firstStep) handleClose();
    else setStep(target);
  };

  if (!tool) return null;

  const steps = [
    ...(withScope ? [t("datasets:label.configureScope")] : []),
    ...(Object.values(tool.schema.properties).length > 0 || !withScope
      ? [t("datasets:label.configureParameters")]
      : []),
  ];

  const totalColumns = Object.keys(columnTypes).length;
  const isDocument = isDocumentNotebook(notebook);

  return (
    <Dialog
      open={open}
      onClose={() => {}}
      slotProps={{
        backdrop: {
          sx: {
            backgroundColor: "rgba(0, 0, 0, 0.7)",
          },
        },
        paper: {
          sx: {
            width: { xs: "95%", md: "1400px" },
            maxWidth: "100%",
            borderRadius: 2,
            height: "90vh",
            display: "flex",
            flexDirection: "column",
            overflow: "hidden",
            bgcolor: theme.palette.background.default,
            backgroundImage: "none",
            border: `1px solid ${theme.palette.ui.borderDark}`,
          },
        },
      }}
    >
      {/* HEADER */}
      <Box
        sx={{
          p: 4,
          borderBottom: "1px solid",
          borderColor: theme.palette.ui.borderDark,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 4,
          flexShrink: 0,
        }}
      >
        <Typography variant="h6" fontWeight="600" sx={{ whiteSpace: "nowrap" }}>
          {t("datasets:label.configureToolTitle", {
            toolType: tool.type,
            toolName: tool.display_name,
          })}
        </Typography>

        <Box sx={{ flex: 1 }}>
          <Stepper activeStep={step - firstStep}>
            {steps.map((label) => (
              <Step key={label} completed={false}>
                <StepLabel>{label}</StepLabel>
              </Step>
            ))}
          </Stepper>
        </Box>

        <IconButton onClick={handleClose}>
          <Close />
        </IconButton>
      </Box>

      {/* SPLIT CONTENT */}
      <Box
        sx={{
          flex: 1,
          display: "flex",
          overflow: "hidden",
          minHeight: 0,
        }}
      >
        {/* LEFT — Configuration form */}
        <Box
          sx={{
            flex: 1,
            display: "flex",
            flexDirection: "column",
            overflow: "hidden",
            p: 4,
            borderRight: "1px solid",
            borderColor: theme.palette.ui.borderDark,
            minWidth: 0,
            minHeight: 0,
          }}
        >
          <FormSection
            step={step}
            setStep={goToStep}
            handleClose={handleClose}
            tool={tool}
            notebook={notebook}
          />
        </Box>

        {/* RIGHT — Description + Dataset Preview */}
        <Box
          sx={{
            width: { xs: "100%", md: "450px" },
            flexShrink: 0,
            display: "flex",
            flexDirection: "column",
            overflow: "hidden",
            bgcolor: theme.palette.ui.panelLight,
          }}
        >
          {/* About section */}
          <Box
            sx={{
              p: 4,
              borderBottom: "1px solid",
              borderColor: theme.palette.ui.borderDark,
              overflow: "auto",
              flex: 1,
            }}
          >
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 2,
                mb: 3,
              }}
            >
              <InfoOutlinedIcon
                sx={{ fontSize: 20, color: theme.palette.primary.main }}
              />
              <Typography
                variant="subtitle1"
                fontWeight={600}
                sx={{ color: theme.palette.primary.main }}
              >
                {t("datasets:label.aboutTool", {
                  toolName: tool.display_name,
                })}
              </Typography>
            </Box>

            <Typography
              variant="body2"
              sx={{
                color: "text.secondary",
                lineHeight: 1.6,
                mb: 4,
              }}
            >
              {tool.description || t("common:noDescription")}
            </Typography>

            <Box
              onClick={imageFailed ? undefined : () => setImageOpen(true)}
              sx={{
                cursor: imageFailed ? "default" : "pointer",
                transition: "opacity 0.2s",
                "&:hover": { opacity: imageFailed ? 1 : 0.8 },
              }}
            >
              <ToolImage
                tool={tool}
                onError={() => setImageFailed(true)}
                style={{
                  height: "auto",
                  maxHeight: "200px",
                  objectFit: "contain",
                  display: "block",
                }}
                fallbackSx={{
                  height: 160,
                  bgcolor: theme.palette.ui.border,
                  border: `1px solid ${theme.palette.divider}`,
                  borderRadius: 1.5,
                }}
              />
            </Box>

            {/* Image lightbox */}
            <Dialog
              open={imageOpen}
              onClose={() => setImageOpen(false)}
              maxWidth={false}
              slotProps={{
                backdrop: {
                  sx: { backgroundColor: "rgba(0, 0, 0, 0.85)" },
                },
                paper: {
                  sx: {
                    bgcolor: "transparent",
                    boxShadow: "none",
                    backgroundImage: "none",
                    overflow: "visible",
                  },
                },
              }}
            >
              <Box sx={{ position: "relative" }}>
                <IconButton
                  onClick={() => setImageOpen(false)}
                  sx={{
                    position: "absolute",
                    top: -40,
                    right: -40,
                    color: "white",
                  }}
                >
                  <Close />
                </IconButton>
                <ToolImage
                  tool={tool}
                  style={{
                    width: "auto",
                    height: "auto",
                    maxWidth: "90vw",
                    maxHeight: "85vh",
                    objectFit: "contain",
                    display: "block",
                    borderRadius: 8,
                  }}
                />
              </Box>
            </Dialog>
          </Box>

          {/* Dataset Preview section */}
          {isDocument ? (
            <Box sx={{ flex: 1, overflow: "auto", p: 4, minHeight: 0 }}>
              <Box
                sx={{ display: "flex", alignItems: "center", gap: 2, mb: 3 }}
              >
                <TableChartIcon
                  sx={{ fontSize: 20, color: theme.palette.primary.main }}
                />
                <Typography
                  variant="subtitle1"
                  fontWeight={600}
                  sx={{ color: theme.palette.primary.main }}
                >
                  {t("datasets:documentNotebook.documentItems")}
                </Typography>
              </Box>
              <DocumentComposition columnTypes={columnTypes} />
            </Box>
          ) : (
            <Box
              sx={{
                flex: 1,
                display: "flex",
                flexDirection: "column",
                overflow: "hidden",
                p: 4,
                minHeight: 0,
              }}
            >
              <Box
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 2,
                  mb: 2,
                }}
              >
                <TableChartIcon
                  sx={{ fontSize: 20, color: theme.palette.primary.main }}
                />
                <Typography
                  variant="subtitle1"
                  fontWeight={600}
                  sx={{ color: theme.palette.primary.main, flex: 1 }}
                >
                  {t("datasets:label.datasetPreview")}
                </Typography>
                <Typography
                  variant="caption"
                  sx={{ color: "text.secondary", flexShrink: 0 }}
                >
                  {notebook?.name} – {totalColumns} {t("common:columns")}
                </Typography>
              </Box>

              <Box sx={{ flex: 1, overflow: "auto", minHeight: 0 }}>
                <DatasetTable
                  fetchPage={fetchDatasetPage}
                  deps={[tableKind, tableId]}
                  initialPageSize={3}
                  tableSource={table}
                  columnTypes={columnTypes}
                  enableTopToolbar={false}
                  enableRowsPerPageSelector={false}
                />
              </Box>
            </Box>
          )}
        </Box>
      </Box>
    </Dialog>
  );
}
