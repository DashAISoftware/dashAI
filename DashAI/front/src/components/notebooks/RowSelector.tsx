import { useEffect, useId, useState, type ReactNode } from "react";
import { Box, TextField, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import DashButton from "../shared/DashButton";
import FormSchemaFieldCard from "../shared/FormSchemaFieldCard";
import SegmentedControl from "../shared/SegmentedControl";

interface RowSelectorProps {
  totalRows: number;
  onSelectionChange: (rows: number[]) => void;
  initialRows?: number[] | null;
}

function FieldLabel({
  htmlFor,
  children,
}: {
  htmlFor: string;
  children: ReactNode;
}) {
  return (
    <Typography
      component="label"
      htmlFor={htmlFor}
      sx={{ display: "block", mb: 1, fontSize: 12, color: "text.secondary" }}
    >
      {children}
    </Typography>
  );
}

export function RowSelector({
  totalRows,
  onSelectionChange,
  initialRows,
}: RowSelectorProps) {
  const { t } = useTranslation(["datasets", "common"]);
  const fieldId = useId();
  const [selectedRows, setSelectedRows] = useState<number[]>([]);
  const [selectionMode, setSelectionMode] = useState("range");
  const [rangeStart, setRangeStart] = useState("");
  const [rangeEnd, setRangeEnd] = useState("");
  const [indicesInput, setIndicesInput] = useState("");
  const lastRow = totalRows > 0 ? String(totalRows - 1) : "";

  useEffect(() => {
    if (initialRows) {
      if (initialRows.length === 0) {
        setSelectedRows([]);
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
      }
    }
  }, []);

  useEffect(() => {
    if (indicesInput === "all") {
      setRangeStart("0");
      setRangeEnd(lastRow);
    }
  }, [indicesInput, lastRow]);

  useEffect(() => {
    onSelectionChange(selectedRows);
  }, [selectedRows]);

  const handleSelectAllRows = () => {
    setSelectedRows([]);
    setRangeStart("0");
    setRangeEnd(lastRow);
    setIndicesInput("all");
  };

  const handleRangeChange = (start: string, end: string) => {
    setRangeStart(start);
    setRangeEnd(end);

    const s = parseInt(start, 10);
    const e = parseInt(end, 10);

    if (!isNaN(s) && !isNaN(e) && s >= 0 && e >= s && e < totalRows) {
      const rows = Array.from({ length: e - s + 1 }, (_, i) => s + i);
      if (rows.length === totalRows) {
        setSelectedRows([]);
        setIndicesInput("all");
      } else {
        setSelectedRows(rows);
        setIndicesInput(rows.join(","));
      }
    } else {
      setSelectedRows([]);
      setIndicesInput("");
    }
  };

  const handleIndicesChange = (value: string) => {
    setIndicesInput(value);

    if (value.trim().toLowerCase() === "all") {
      setSelectedRows([]);
      setRangeStart("0");
      setRangeEnd(lastRow);
      return;
    }

    const indices = value
      .split(",")
      .map((v) => parseInt(v.trim(), 10))
      .filter((n) => !isNaN(n) && n >= 0 && n < totalRows);

    if (indices.length === totalRows) {
      setSelectedRows([]);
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
    <FormSchemaFieldCard
      label={t("datasets:label.selectionMode")}
      headerRight={
        <DashButton tone="text" onClick={handleSelectAllRows}>
          {t("common:selectAll")}
        </DashButton>
      }
    >
      <SegmentedControl
        ariaLabel={t("datasets:label.selectionMode")}
        value={selectionMode}
        onChange={setSelectionMode}
        options={[
          { value: "range", label: t("datasets:label.byRange") },
          { value: "indices", label: t("datasets:label.byIndices") },
        ]}
      />
      <Box sx={{ mt: 3 }}>
        {selectionMode === "range" ? (
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
              gap: 3,
            }}
          >
            <Box>
              <FieldLabel htmlFor={`${fieldId}-start`}>
                {t("datasets:label.startIndex")}
              </FieldLabel>
              <TextField
                id={`${fieldId}-start`}
                type="number"
                size="small"
                value={rangeStart}
                onChange={(e) => handleRangeChange(e.target.value, rangeEnd)}
                fullWidth
                slotProps={{
                  htmlInput: { min: 0, max: totalRows - 1 },
                }}
              />
            </Box>
            <Box>
              <FieldLabel htmlFor={`${fieldId}-end`}>
                {t("datasets:label.endIndex")}
              </FieldLabel>
              <TextField
                id={`${fieldId}-end`}
                type="number"
                size="small"
                value={rangeEnd}
                onChange={(e) => handleRangeChange(rangeStart, e.target.value)}
                fullWidth
                slotProps={{
                  htmlInput: { min: 0, max: totalRows - 1 },
                }}
              />
            </Box>
          </Box>
        ) : (
          <Box>
            <FieldLabel htmlFor={`${fieldId}-indices`}>
              {t("datasets:label.indices")}
            </FieldLabel>
            <TextField
              id={`${fieldId}-indices`}
              placeholder={t("datasets:label.rowIndicesPlaceholder")}
              value={indicesInput}
              onChange={(e) => handleIndicesChange(e.target.value)}
              fullWidth
              size="small"
            />
          </Box>
        )}
      </Box>
      <Box
        sx={{
          display: "flex",
          flexWrap: "wrap",
          columnGap: 4,
          rowGap: 1,
          mt: 3,
          pt: 2.5,
          borderTop: 1,
          borderColor: "divider",
        }}
      >
        <Typography
          sx={{
            fontSize: 12,
            color: "text.secondary",
            overflowWrap: "anywhere",
          }}
        >
          {selectedRows.length === 0
            ? t("datasets:label.selectedRowsAll")
            : t("datasets:label.selectedRows", {
                count: selectedRows.length,
                value: selectedRows.join(", "),
              })}
        </Typography>
        <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
          {t("datasets:label.totalRowsCount", { total: totalRows })}
        </Typography>
      </Box>
    </FormSchemaFieldCard>
  );
}
