import React, { useEffect, useState } from "react";
import PropTypes from "prop-types";

import { Box, Switch, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import WarningAmberOutlinedIcon from "@mui/icons-material/WarningAmberOutlined";
import TuneOutlinedIcon from "@mui/icons-material/TuneOutlined";
import Callout from "../../shared/Callout";
import LoadingText from "../../shared/LoadingText";
import SessionConfigBar, {
  ConfigEmpty,
} from "../sessionConfig/SessionConfigBar";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import SplitDatasetRows from "./SplitDatasetRows";
import PreprocessingPurpose from "./PreprocessingPurpose";
import { useTranslation } from "react-i18next";
import { useModels } from "../ModelsContext";
import {
  buildSplitsPayload,
  STRATEGY_KINDS,
  SPLIT_TYPES,
} from "../../../utils/splitsPayload";
import { useTaskMetadata } from "../../../hooks/useTaskMetadata";
/**
 * Step of the session wizard: configure the evaluation strategy, partitions,
 * and whether preprocessing converters should be applied before column
 * selection. Column selection itself lives in SelectColumnsStep.
 * @param {object} newExp object that contains the Session wizard state
 * @param {function} setNewExp updates the session wizard state (newExp)
 * @param {function} setNextEnabled function to enable or disable the "Next" button
 * @param {string} evaluationStrategy the evaluation strategy selected for the session
 * @param {function} setEvaluationStrategy function to update the evaluation strategy
 * @param {object} dataset the selected dataset
 * @param {object} datasetInfo dataset metadata fetched by the parent step
 * @param {boolean} infoLoading whether datasetInfo is still being fetched
 */
function PrepareDatasetStep({
  newExp,
  setNewExp,
  setNextEnabled,
  dataset,
  evaluationStrategy,
  setEvaluationStrategy,
  datasetInfo,
  infoLoading,
}) {
  const { setSessionRightContent } = useModels();
  const { t } = useTranslation(["experiments", "models", "common"]);
  const theme = useTheme();

  const [applyPreprocessing, setApplyPreprocessing] = useState(
    Boolean(newExp.applyPreprocessing),
  );

  // Values submitted by the schema generated splitter form, and whether that
  // form currently reports a validation error.
  const [splitterParams, setSplitterParams] = useState(null);
  const [paramsError, setParamsError] = useState(false);
  // The same for the options the evaluation strategy declares, if any. Null
  // until its form reports values: the session then takes the defaults.
  // Seeded from the session being built, so coming back to this step keeps
  // what was chosen.
  const [strategyParams, setStrategyParams] = useState(
    newExp.strategy_params ?? null,
  );
  const [strategyParamsError, setStrategyParamsError] = useState(false);

  // The splitter of the selected strategy, among those it takes. Resolved
  // from what the strategy and the task declare, so a time series cannot be
  // handed a shuffling one.
  const [splitter, setSplitter] = useState(null);
  // The partitions that receive rows, as the splitter's preview says. They
  // decide the metrics the session records.
  const [splitPartitions, setSplitPartitions] = useState(null);
  // The split shape of the selected strategy, reported by the backend. The
  // screens used to compare strategy names, which is why a new strategy
  // rendered nothing at all.
  const [strategyKind, setStrategyKind] = useState(null);
  const [groupColumn, setGroupColumn] = useState("");

  const defaultParitionsIndex = {
    train: [],
    validation: [],
    test: [],
  };
  const [datasetPartitionsIndex, setDatasetPartitionsIndex] = useState({});

  const [rowsPartitionsIndex, setRowsPartitionsIndex] = useState(
    defaultParitionsIndex,
  );
  const [splitType, setSplitType] = useState("");

  const [splitsReady, setSplitsReady] = useState(false);

  // Session preprocessing is fitted once per partition, so it is offered only
  // once the strategy is known to carve some. One that carves nothing (the
  // only one a task without a target offers) leaves nothing to fit it on, and
  // a task none of whose columns may be transformed says it takes none.
  const taskMetadata = useTaskMetadata(newExp.task_name);
  const offersPreprocessing =
    Boolean(strategyKind) &&
    strategyKind !== STRATEGY_KINDS.FULL &&
    taskMetadata?.takes_preprocessing !== false;

  useEffect(() => {
    if (
      datasetInfo &&
      (datasetInfo.train_indices ||
        datasetInfo.val_indices ||
        datasetInfo.test_indices)
    ) {
      setDatasetPartitionsIndex({
        train: datasetInfo.train_indices || [],
        validation: datasetInfo.val_indices || [],
        test: datasetInfo.test_indices || [],
      });
    }
  }, [datasetInfo]);

  const updateExperiment = () => {
    const updatedExpData = {
      ...newExp,
      evaluation_strategy: evaluationStrategy,
      strategy_params: strategyParams,
      applyPreprocessing: applyPreprocessing,
      splitPartitions,
    };

    // A strategy that carves nothing resolves no splitter, so the session
    // keeps the empty splits payload it started with.
    const splitterName =
      strategyKind && strategyKind !== STRATEGY_KINDS.FULL
        ? splitter?.name
        : null;
    if (splitterName) {
      // Holdout and cross-validation keep the shape their screens read back;
      // any other strategy stores its splitter's parameters alone.
      const splitTypeOf = {
        [STRATEGY_KINDS.HOLDOUT]: splitType,
        [STRATEGY_KINDS.CV]: SPLIT_TYPES.CV,
      };
      updatedExpData.splits = buildSplitsPayload({
        splitterName,
        splitType: splitTypeOf[strategyKind],
        params: {
          ...(splitterParams ?? {}),
          // The group column select is rendered by hand, so its value is not
          // part of the generated form's values.
          ...(splitter?.schema?.properties?.group_column
            ? { group_column: groupColumn }
            : {}),
        },
        indexes:
          splitType === SPLIT_TYPES.PREDEFINED
            ? datasetPartitionsIndex
            : rowsPartitionsIndex,
      });
    }

    setNewExp(updatedExpData);
  };

  useEffect(() => {
    if (splitsReady) {
      updateExperiment();
      setNextEnabled(true);
    } else {
      setNextEnabled(false);
    }
  }, [
    splitsReady,
    splitType,
    splitterParams,
    splitter,
    splitPartitions,
    strategyKind,
    groupColumn,
    evaluationStrategy,
    strategyParams,
    applyPreprocessing,
    rowsPartitionsIndex,
    datasetPartitionsIndex,
  ]);

  // Push SplitDatasetRows (or loading spinner) into the right bar
  useEffect(() => {
    if (infoLoading) {
      setSessionRightContent(
        <SessionConfigBar
          title={t("models:label.configureSession")}
          Icon={TuneOutlinedIcon}
        >
          <ConfigEmpty>
            <LoadingText>
              {t("models:sessionConfig.loadingDataset")}
            </LoadingText>
          </ConfigEmpty>
        </SessionConfigBar>,
      );
      return () => setSessionRightContent(null);
    }
    setSessionRightContent(
      <SessionConfigBar
        title={t("models:label.configureSession")}
        Icon={TuneOutlinedIcon}
      >
        <SplitDatasetRows
          datasetId={dataset?.id}
          datasetInfo={datasetInfo}
          rowsPartitionsIndex={rowsPartitionsIndex}
          setRowsPartitionsIndex={setRowsPartitionsIndex}
          setSplitsReady={setSplitsReady}
          setSplitPartitions={setSplitPartitions}
          splitType={splitType}
          setSplitType={setSplitType}
          SPLIT_TYPES={SPLIT_TYPES}
          splitterParams={splitterParams}
          setSplitterParams={setSplitterParams}
          paramsError={paramsError}
          setParamsError={setParamsError}
          evaluationStrategy={evaluationStrategy}
          setEvaluationStrategy={setEvaluationStrategy}
          strategyParams={strategyParams}
          setStrategyParams={setStrategyParams}
          strategyParamsError={strategyParamsError}
          setStrategyParamsError={setStrategyParamsError}
          splitter={splitter}
          setSplitter={setSplitter}
          strategyKind={strategyKind}
          setStrategyKind={setStrategyKind}
          groupColumn={groupColumn}
          setGroupColumn={setGroupColumn}
          inputColumnNames={datasetInfo.column_names || []}
          taskName={newExp.task_name}
        />
      </SessionConfigBar>,
    );
    return () => setSessionRightContent(null);
  }, [
    infoLoading,
    datasetInfo,
    rowsPartitionsIndex,
    splitType,
    splitterParams,
    paramsError,
    evaluationStrategy,
    strategyParamsError,
    splitter,
    strategyKind,
    groupColumn,
    dataset?.id,
  ]);

  const missingEntries = Object.entries(datasetInfo?.nan ?? {}).filter(
    ([, count]) => count > 0,
  );

  return (
    <React.Fragment>
      {!infoLoading && missingEntries.length > 0 && (
        <Callout
          tone={theme.palette.warning.main}
          Icon={WarningAmberOutlinedIcon}
          title={t("experiments:label.missingValuesDetected")}
        >
          <Box
            component="ul"
            sx={{
              listStyle: "none",
              m: 0,
              mt: 2,
              p: 0,
              display: "grid",
              columnGap: 6,
              rowGap: 1,
              gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))",
            }}
          >
            {missingEntries.map(([column, count]) => (
              <Box
                component="li"
                key={column}
                sx={{
                  display: "flex",
                  alignItems: "baseline",
                  gap: 2,
                  fontSize: "subtitle2.fontSize",
                  minWidth: 0,
                }}
              >
                <Box
                  component="span"
                  sx={{
                    flex: 1,
                    minWidth: 0,
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                  }}
                >
                  {column}
                </Box>
                <Box
                  component="span"
                  sx={{ color: "text.secondary", whiteSpace: "nowrap" }}
                >
                  <Box
                    component="span"
                    sx={{
                      fontFamily: "fontFamilyMono",
                      color: "warning.main",
                      mr: 1,
                    }}
                  >
                    {count}
                  </Box>
                  {t("experiments:label.missingValues")}
                </Box>
              </Box>
            ))}
          </Box>
          <Typography
            variant="subtitle2"
            sx={{ color: "text.secondary", mt: 2 }}
          >
            {t("experiments:label.recommendPreprocessMissingValues")}
          </Typography>
        </Callout>
      )}

      {offersPreprocessing && (
        <FormSchemaFieldCard
          label={t("models:label.applyPreprocessing")}
          headerRight={
            <Switch
              size="small"
              checked={applyPreprocessing}
              onChange={(event) => setApplyPreprocessing(event.target.checked)}
              slotProps={{
                input: { "aria-label": t("models:label.applyPreprocessing") },
              }}
            />
          }
        >
          <Typography
            variant="body2"
            sx={{ lineHeight: 1.45, color: "text.secondary" }}
          >
            {t("models:label.applyPreprocessingDescription")}
          </Typography>
          <PreprocessingPurpose strategyKind={strategyKind} />
        </FormSchemaFieldCard>
      )}
    </React.Fragment>
  );
}

PrepareDatasetStep.propTypes = {
  newExp: PropTypes.shape({
    id: PropTypes.string,
    name: PropTypes.string,
    dataset: PropTypes.object,
    task_name: PropTypes.string,
    column_roles: PropTypes.object,
    splits: PropTypes.object,
    step: PropTypes.string,
    created: PropTypes.instanceOf(Date),
    last_modified: PropTypes.instanceOf(Date),
    runs: PropTypes.array,
    applyPreprocessing: PropTypes.bool,
  }),
  setNewExp: PropTypes.func.isRequired,
  setNextEnabled: PropTypes.func.isRequired,
  dataset: PropTypes.object.isRequired,
  evaluationStrategy: PropTypes.string,
  setEvaluationStrategy: PropTypes.func,
  datasetInfo: PropTypes.object,
  infoLoading: PropTypes.bool,
};
export default PrepareDatasetStep;
