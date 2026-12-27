import React from "react";
import { Box, Typography, Autocomplete, TextField, Chip } from "@mui/material";
import { formatDate } from "../../../pages/results/constants/formatDate";
import DatasetSheet from "../../shared/DatasetSheet";
import { useTranslation } from "react-i18next";

const TASK_KEY_MAP = {
  "Tabular Classification": "tabularClassification",
  "Image Classification": "imageClassification",
  "Text Classification": "textClassification",
  Translation: "translation",
  Regression: "regression",
  Forecasting: "forecasting",
  EDA: "eda",
};

export default function DatasetAutocomplete({
  datasets,
  selectedDataset,
  setSelectedDataset,
  showDetails = true,
  compact = false,
}) {
  const { t, i18n } = useTranslation(["datasets", "common"]);

  const TASK_TRANSLATIONS = {
    tabularClassification: () => t("datasets:task.tabularClassification"),
    imageClassification: () => t("datasets:task.imageClassification"),
    textClassification: () => t("datasets:task.textClassification"),
    translation: () => t("datasets:task.translation"),
    regression: () => t("datasets:task.regression"),
    forecasting: () => t("datasets:task.forecasting"),
    eda: () => t("datasets:task.eda"),
  };

  const getTaskLabel = (dataset) => {
    if (!dataset?.task) return null;
    const key = TASK_KEY_MAP[dataset.task];
    return TASK_TRANSLATIONS[key] ? TASK_TRANSLATIONS[key]() : dataset.task;
  };

  return (
    <Box width="100%">
      <Box sx={{ width: "100%", mx: "auto" }}>
        <Autocomplete
          data-tour="models-dataset-selection"
          options={datasets}
          getOptionLabel={(option) => option.name}
          isOptionEqualToValue={(opt, val) => opt.id === val.id}
          value={selectedDataset}
          onChange={(event, newValue) => {
            setSelectedDataset(newValue);
          }}
          size={compact ? "small" : "medium"}
          renderInput={(params) => (
            <TextField
              {...params}
              label={compact ? undefined : t("datasets:label.selectDataset")}
              variant="outlined"
              placeholder={t("datasets:label.typeToSearchDatasets")}
              slotProps={
                compact
                  ? {
                      htmlInput: {
                        ...params.inputProps,
                        "aria-label": t("datasets:label.selectDataset"),
                      },
                    }
                  : undefined
              }
            />
          )}
          renderOption={(props, option) => {
            const { key, ...rootProps } = props;
            if (compact) {
              const sizeLine =
                option.total_rows != null && option.total_columns != null
                  ? t("datasets:label.rowsColumns", {
                      rows: option.total_rows.toLocaleString(i18n.language),
                      columns: option.total_columns.toLocaleString(
                        i18n.language,
                      ),
                    })
                  : null;
              const meta = [getTaskLabel(option), sizeLine]
                .filter(Boolean)
                .join(", ");
              return (
                <Box component="li" key={key} {...rootProps}>
                  <Box sx={{ minWidth: 0, py: 0.25 }}>
                    <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                      {option.name}
                    </Typography>
                    {meta && (
                      <Typography
                        variant="body2"
                        sx={{ color: "text.secondary" }}
                      >
                        {meta}
                      </Typography>
                    )}
                  </Box>
                </Box>
              );
            }
            return (
              <Box component="li" key={key} {...rootProps}>
                <Box
                  sx={{
                    display: "flex",
                    flexDirection: "column",
                    width: "100%",
                    gap: 1,
                  }}
                >
                  <Typography variant="body1" fontWeight="medium">
                    {option.name}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    {getTaskLabel(option)
                      ? getTaskLabel(option)
                      : `${t("common:created")}: ${formatDate(option.created)}`}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {t("datasets:label.rowsColumnsInfo", {
                      totalRows: option.total_rows ?? "?",
                      totalColumns: option.total_columns ?? "?",
                    })}
                  </Typography>
                </Box>
              </Box>
            );
          }}
          sx={{ mb: compact ? 0 : 6 }}
        />

        {showDetails && selectedDataset && compact && (
          <DatasetSheet dataset={selectedDataset} />
        )}
        {showDetails && selectedDataset && !compact && (
          <Box
            sx={{
              mt: 6,
              p: 6,
              border: 1,
              borderColor: "divider",
              borderRadius: 2,
            }}
          >
            <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
              <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
                <Typography variant="body2" fontWeight="medium">
                  {t("common:name")}:
                </Typography>
                <Chip label={selectedDataset.name} size="small" />
              </Box>
              <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
                <Typography variant="body2" fontWeight="medium">
                  {getTaskLabel(selectedDataset)
                    ? t("datasets:label.task", "Task")
                    : t("common:created")}
                  :
                </Typography>
                <Typography variant="body2">
                  {getTaskLabel(selectedDataset) ??
                    formatDate(selectedDataset.created)}
                </Typography>
              </Box>
              <Typography variant="body2" fontWeight="medium">
                {t("datasets:label.rowsColumnsInfo", {
                  totalRows: selectedDataset.total_rows ?? "?",
                  totalColumns: selectedDataset.total_columns ?? "?",
                })}
              </Typography>
            </Box>
          </Box>
        )}
      </Box>
    </Box>
  );
}
