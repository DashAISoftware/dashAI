import { useEffect, useMemo, useState } from "react";
import PropTypes from "prop-types";
import {
  Box,
  Typography,
  ToggleButtonGroup,
  ToggleButton,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { ViewList, ViewModule } from "@mui/icons-material";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import SearchBar from "../../threeSectionLayout/SearchBar";
import ToolList from "../../notebooks/tool/ToolList";
import ToolGrid from "../../notebooks/tool/ToolGrid";
import { getComponents } from "../../../api/component";
import { evaluateColumnEligibility } from "../../../utils/columnEligibility";
import { getColumnTypeListLabel } from "../../../utils/typesLists";
import FormSessionConverterSection from "./FormSessionConverterSection";
import { buildStepDisplayNames, stateToOptions } from "./sessionColumnRefs";
import { tableOf } from "../../../utils/tableSource";

/**
 * Converters-only sidebar for the session wizard's preprocessing step,
 * styled like the notebook module's own converters picker (same SearchBar,
 * ToolList/ToolGrid, category accordion, list/grid toggle). Unlike the
 * notebook flow, picking a converter here never fits anything or POSTs
 * anywhere: FormSessionConverterSection just appends the configured step to
 * newExp.preprocessing.
 *
 * A new converter always lands at the end of the chain, so it is offered
 * (and scoped) against the estimated final dataset state: the surviving
 * candidate columns plus everything earlier steps produced, never the
 * output column. The catalog is the backend's session catalog
 * (`inSession`): the backend leaves out the converters a session cannot
 * run, so nothing is filtered here.
 */
export default function SessionConvertersRightBar({
  newExp,
  setNewExp,
  dataset,
  structure,
}) {
  const theme = useTheme();
  const { t } = useTranslation(["models", "datasets", "common"]);
  const { enqueueSnackbar } = useSnackbar();
  const [converters, setConverters] = useState([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [viewMode, setViewMode] = useState("list");

  useEffect(() => {
    let cancelled = false;
    getComponents({
      selectTypes: ["Converter"],
      dataKind: "dataset",
      inSession: true,
    })
      .then((data) => {
        if (!cancelled) setConverters(Array.isArray(data) ? data : []);
      })
      .catch((error) => {
        console.error("Failed to fetch converters:", error);
        enqueueSnackbar(t("datasets:error.fetchingConverters"), {
          variant: "error",
        });
      });
    return () => {
      cancelled = true;
    };
  }, [t]);

  // Type-level friendly names (e.g. "Simple Imputer" for "SimpleImputer"),
  // used to label earlier steps' output blocks, numbered the same way
  // AppliedConvertersView numbers repeated converter types.
  const convertersMeta = useMemo(
    () => Object.fromEntries(converters.map((c) => [c.name, c])),
    [converters],
  );
  const stepDisplayNames = useMemo(
    () => buildStepDisplayNames(newExp.preprocessing, convertersMeta),
    [newExp.preprocessing, convertersMeta],
  );
  const finalState = structure?.final;

  const { columnTypes: allColumnTypes } = useMemo(
    () => stateToOptions(finalState, stepDisplayNames, t),
    [finalState, stepDisplayNames, t],
  );

  const datasetColumns = useMemo(
    () =>
      Object.entries(allColumnTypes || {}).map(
        ([columnName, typeInfo], idx) => ({
          id: idx,
          columnName,
          valueType: typeInfo.type || t("common:unknown"),
          dataType: typeInfo.dtype || t("common:unknown"),
          order: idx,
        }),
      ),
    [allColumnTypes, t],
  );

  const validateConverter = (converter) => {
    if (!datasetColumns.length) return { disabled: false, tooltip: "" };

    const { validColumns, shortfall, restrictions, restricted } =
      evaluateColumnEligibility(converter?.metadata, datasetColumns, {
        unknownLabel: t("common:unknown"),
      });

    let disabled = shortfall !== null;
    let tooltip =
      converter.description || converter.metadata?.short_description || "";

    if (shortfall !== null) {
      const key =
        shortfall.kind === "exact"
          ? "datasets:error.requiresExactColumns"
          : "datasets:error.requiresMinColumns";
      tooltip += `\n\n${t(key, {
        required: shortfall.required,
        available: shortfall.available,
        count: shortfall.required,
      })}`;
    }

    if (validColumns.length === 0 && restricted && restrictions.length > 0) {
      disabled = true;
      tooltip += `\n\n${t("datasets:error.noValidColumnsWithDtypesMentioned", {
        dtypes: getColumnTypeListLabel(restrictions, t),
      })}`;
    }

    return { disabled, tooltip, validColumns };
  };

  const validatedConverters = useMemo(
    () =>
      converters.map((converter) => {
        const validation = validateConverter(converter);
        return { ...converter, ...validation };
      }),
    [converters, datasetColumns, t],
  );

  const filteredConverters = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return validatedConverters;
    const tokens = query.split(/\s+/).filter(Boolean);
    return validatedConverters.filter((item) => {
      const displayName = (item.display_name || item.name || "").toLowerCase();
      return tokens.every((token) => displayName.includes(token));
    });
  }, [searchQuery, validatedConverters]);

  // Stable identity across re-renders (e.g. every keystroke in the search
  // box) so ConfigureToolModal never remounts FormSessionConverterSection,
  // and loses in-progress scope/parameter input, while it's open.
  const SessionFormSection = useMemo(() => {
    function Wrapped(sectionProps) {
      return (
        <FormSessionConverterSection
          {...sectionProps}
          newExp={newExp}
          setNewExp={setNewExp}
          finalState={finalState || []}
          stepDisplayNames={stepDisplayNames}
          tableSource={tableOf("dataset", dataset?.id)}
        />
      );
    }
    return Wrapped;
  }, [newExp, setNewExp, finalState, stepDisplayNames, dataset]);

  // The notebook tool screens read the session's dataset through this
  // stand-in for a notebook.
  const sessionNotebook = useMemo(
    () => ({ tableSource: tableOf("dataset", dataset?.id) }),
    [dataset?.id],
  );

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
        height: "100%",
        width: "100%",
      }}
    >
      <Box
        sx={{
          p: 4,
          borderBottom: `1px solid ${theme.palette.ui.border}`,
          flexShrink: 0,
        }}
      >
        <SearchBar
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          onClear={() => setSearchQuery("")}
          placeholder={t("datasets:label.searchConverters")}
        />
      </Box>
      <Box
        sx={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          px: 4,
          py: 2,
          borderBottom: `1px solid ${theme.palette.ui.border}`,
          flexShrink: 0,
        }}
      >
        <Typography variant="caption" sx={{ color: "text.secondary" }}>
          {t("datasets:label.viewMode")}
        </Typography>
        <ToggleButtonGroup
          value={viewMode}
          exclusive
          onChange={(_, newMode) => newMode && setViewMode(newMode)}
          size="small"
        >
          <ToggleButton value="list">
            <ViewList sx={{ fontSize: 18 }} />
          </ToggleButton>
          <ToggleButton value="grid">
            <ViewModule sx={{ fontSize: 18 }} />
          </ToggleButton>
        </ToggleButtonGroup>
      </Box>
      {(() => {
        const ListComponent = viewMode === "list" ? ToolList : ToolGrid;
        const containerSx =
          viewMode === "list"
            ? {
                flex: 1,
                overflowY: "auto",
                overflowX: "hidden",
                p: 4,
                minWidth: 0,
              }
            : { flex: 1, overflow: "auto", p: 4 };
        return (
          <Box sx={containerSx}>
            <ListComponent
              tools={filteredConverters}
              notebook={sessionNotebook}
              FormComponent={SessionFormSection}
            />
          </Box>
        );
      })()}
    </Box>
  );
}

SessionConvertersRightBar.propTypes = {
  newExp: PropTypes.object.isRequired,
  setNewExp: PropTypes.func.isRequired,
  dataset: PropTypes.object,
  // The chain's estimated structure (see usePreprocessingStructure).
  structure: PropTypes.object,
};
