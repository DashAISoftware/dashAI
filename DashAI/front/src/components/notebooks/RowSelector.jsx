import { useState, useEffect } from "react";
import {
  Typography,
  Button,
  TextField,
  FormControl,
  FormLabel,
  RadioGroup,
  FormControlLabel,
  Radio,
  Box,
  Stack,
  Divider,
} from "@mui/material";
import { useTranslation } from "react-i18next";
import { useTheme } from "@mui/material/styles";

const noRangeErrors = { start: null, end: null };

const getIndexError = (value, totalRows) => {
  const text = String(value).trim();
  if (text === "") return "rowIndexRequired";
  if (!/^\d+$/.test(text) || Number(text) >= totalRows) {
    return "rowIndexOutOfRange";
  }
  return null;
};

const getRangeErrors = (start, end, totalRows) => {
  const errors = {
    start: getIndexError(start, totalRows),
    end: getIndexError(end, totalRows),
  };
  if (!errors.start && !errors.end && Number(end) < Number(start)) {
    errors.end = "rowRangeEndBeforeStart";
  }
  return errors;
};

const getIndicesError = (value, totalRows) => {
  if (value.trim().toLowerCase() === "all") return null;
  const tokens = value
    .split(",")
    .map((token) => token.trim())
    .filter((token) => token !== "");
  if (tokens.length === 0) return "rowIndicesRequired";
  return tokens.every((token) => !getIndexError(token, totalRows))
    ? null
    : "rowIndicesInvalid";
};

export function RowSelector({
  totalRows,
  onSelectionChange,
  onValidationChange = () => {},
  initialRows,
}) {
  const theme = useTheme();
  const [selectedRows, setSelectedRows] = useState([]);
  const [selectionMode, setSelectionMode] = useState("range");
  const [rangeStart, setRangeStart] = useState("");
  const [rangeEnd, setRangeEnd] = useState("");
  const [indicesInput, setIndicesInput] = useState("");
  const [rangeErrors, setRangeErrors] = useState(noRangeErrors);
  const [indicesError, setIndicesError] = useState(null);
  const { t } = useTranslation(["datasets", "common"]);
  const lastRow = totalRows > 0 ? String(totalRows - 1) : "";

  // Initialize selection
  useEffect(() => {
    if (initialRows) {
      if (initialRows.length === 0) {
        setSelectedRows([]); // all
        setRangeStart("0");
        setRangeEnd(lastRow);
        setIndicesInput("all");
      } else {
        const valid = initialRows.filter((i) => Number.isInteger(i) && i >= 0);
        setSelectedRows(valid);
        setIndicesInput(valid.join(","));
        if (valid.length > 0) {
          setRangeStart(String(valid[0]));
          setRangeEnd(String(valid[valid.length - 1]));
        }
        if (valid.some((row, i) => row !== valid[0] + i)) {
          setSelectionMode("indices");
        }
      }
    }
  }, []);

  useEffect(() => {
    if (indicesInput === "all") {
      setRangeStart("0");
      setRangeEnd(lastRow);
    }
  }, [indicesInput, lastRow]);

  // Propagate changes
  useEffect(() => {
    onSelectionChange(selectedRows);
  }, [selectedRows]);

  const isSelectionValid =
    selectionMode === "range"
      ? !rangeErrors.start && !rangeErrors.end
      : !indicesError;

  useEffect(() => {
    onValidationChange(isSelectionValid);
  }, [isSelectionValid, onValidationChange]);

  const errorMessages = {
    rowIndexRequired: t("datasets:error.rowIndexRequired"),
    rowIndexOutOfRange: t("datasets:error.rowIndexOutOfRange", {
      max: totalRows - 1,
    }),
    rowRangeEndBeforeStart: t("datasets:error.rowRangeEndBeforeStart"),
    rowIndicesInvalid: t("datasets:error.rowIndicesInvalid", {
      max: totalRows - 1,
    }),
    rowIndicesRequired: t("datasets:error.rowIndicesRequired"),
  };

  const handleSelectAllRows = () => {
    setRangeErrors(noRangeErrors);
    setIndicesError(null);
    setSelectedRows([]); // all
    setRangeStart("0");
    setRangeEnd(lastRow);
    setIndicesInput("all");
  };

  const handleRangeChange = (start, end) => {
    setRangeStart(start);
    setRangeEnd(end);

    const errors = getRangeErrors(start, end, totalRows);
    setRangeErrors(errors);
    if (errors.start || errors.end) return;
    setIndicesError(null);

    const s = parseInt(start, 10);
    const e = parseInt(end, 10);
    const rows = Array.from({ length: e - s + 1 }, (_, i) => s + i);
    if (rows.length === totalRows) {
      setSelectedRows([]); // all
      setIndicesInput("all");
    } else {
      setSelectedRows(rows);
      setIndicesInput(rows.join(","));
    }
  };

  const handleIndicesChange = (value) => {
    setIndicesInput(value);

    const error = getIndicesError(value, totalRows);
    setIndicesError(error);
    if (error) return;
    setRangeErrors(noRangeErrors);

    if (value.trim().toLowerCase() === "all") {
      setSelectedRows([]); // all
      setRangeStart("0");
      setRangeEnd(lastRow);
      return;
    }

    const indices = [
      ...new Set(
        value
          .split(",")
          .map((v) => parseInt(v.trim(), 10))
          .filter((n) => !isNaN(n) && n >= 0 && n < totalRows),
      ),
    ];

    if (indices.length === totalRows) {
      setSelectedRows([]); // all
      setRangeStart("0");
      setRangeEnd(lastRow);
    } else {
      setSelectedRows(indices);
      if (indices.length > 0) {
        setRangeStart(String(indices[0]));
        setRangeEnd(String(indices[indices.length - 1]));
      } else {
        setRangeStart("");
        setRangeEnd("");
      }
    }
  };

  return (
    <Box sx={{ p: 6 }}>
      <FormControl component="fieldset" sx={{ mb: 6, width: "100%" }}>
        <FormLabel component="legend">
          {t("datasets:label.selectionMode")}
        </FormLabel>

        <Stack
          direction="row"
          alignItems="center"
          justifyContent="space-between"
          sx={{ mt: 2 }}
        >
          <RadioGroup
            row
            value={selectionMode}
            onChange={(e) => setSelectionMode(e.target.value)}
          >
            <FormControlLabel
              value="range"
              control={<Radio />}
              label={t("datasets:label.byRange")}
            />
            <FormControlLabel
              value="indices"
              control={<Radio />}
              label={t("datasets:label.byIndices")}
            />
          </RadioGroup>

          <Button variant="outlined" size="small" onClick={handleSelectAllRows}>
            {t("common:selectAll")}
          </Button>
        </Stack>
      </FormControl>
      {selectionMode === "range" ? (
        <Stack spacing={4} mb={4}>
          <Stack direction="row" spacing={4}>
            <TextField
              label={t("datasets:label.startIndex")}
              type="number"
              size="small"
              value={rangeStart}
              onChange={(e) => handleRangeChange(e.target.value, rangeEnd)}
              error={Boolean(rangeErrors.start)}
              helperText={errorMessages[rangeErrors.start]}
              fullWidth
              slotProps={{
                htmlInput: { min: 0, max: totalRows - 1 },
              }}
            />
            <TextField
              label={t("datasets:label.endIndex")}
              type="number"
              size="small"
              value={rangeEnd}
              onChange={(e) => handleRangeChange(rangeStart, e.target.value)}
              error={Boolean(rangeErrors.end)}
              helperText={errorMessages[rangeErrors.end]}
              fullWidth
              slotProps={{
                htmlInput: { min: 0, max: totalRows - 1 },
              }}
            />
          </Stack>
        </Stack>
      ) : (
        <Stack spacing={4} mb={4}>
          <TextField
            label={t("datasets:label.indices")}
            placeholder={t("datasets:label.rowIndicesPlaceholder")}
            value={indicesInput}
            onChange={(e) => handleIndicesChange(e.target.value)}
            error={Boolean(indicesError)}
            helperText={errorMessages[indicesError]}
            fullWidth
            size="small"
          />
        </Stack>
      )}
      <Divider sx={{ my: 2 }} />
      <Box mt={2}>
        <Typography
          variant="caption"
          sx={{ color: theme.palette.text.secondary }}
        >
          {t("datasets:label.selectedRows", {
            value: !isSelectionValid
              ? t("datasets:label.none")
              : selectedRows.length === 0
                ? t("datasets:label.all")
                : selectedRows.join(", "),
          })}{" "}
          | {t("datasets:label.totalRowsCount", { total: totalRows })}
        </Typography>
      </Box>
    </Box>
  );
}
