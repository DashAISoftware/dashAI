import React, { useState, useEffect, useCallback } from "react";
import PropTypes from "prop-types";
import { Box, Typography } from "@mui/material";
import { useSnackbar } from "notistack";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import { getComponents } from "../../api/component";
import ModelListItem from "../models/model/ModelListItem";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import RightBarSearch from "../threeSectionLayout/panelContainers/RightBarSearch";
import SectionHeader from "../threeSectionLayout/SectionHeader";
import LoadingText from "../shared/LoadingText";
import TipsAndUpdatesOutlinedIcon from "@mui/icons-material/TipsAndUpdatesOutlined";
import InlineExplainerCreator from "./InlineExplainerCreator";
import { useModels } from "../models/ModelsContext";
import LoadingMark from "../shared/logo/LoadingMark";

const matchesQuery = (component, query) =>
  (component.display_name || component.name).toLowerCase().includes(query) ||
  (component.metadata?.description || "").toLowerCase().includes(query);

/**
 * Right-side panel shown while the model detail view is on its Explainers
 * tab. Lists the global/local explainers compatible with the session's task
 * (mirroring the add-models sidebar); clicking one opens the explainer
 * creation stepper with that explainer preselected.
 */
export default function ExplainersSidebar({ run, session, onCreated }) {
  const { enqueueSnackbar } = useSnackbar();
  const { t } = useTranslation(["models", "explainers"]);

  const [globalExplainers, setGlobalExplainers] = useState([]);
  const [localExplainers, setLocalExplainers] = useState([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const { explainerToCreate, openExplainerCreator, closeExplainerCreator } =
    useModels();

  const taskName = session?.task_name;
  const modelName = run?.model_name;

  const fetchExplainers = useCallback(async () => {
    if (!taskName) return;
    try {
      setLoading(true);

      const fetchScope = async (explainerType) => {
        const [taskRelated, modelRelated] = await Promise.all([
          getComponents({
            selectTypes: [explainerType],
            relatedComponent: taskName,
          }),
          modelName
            ? getComponents({
                selectTypes: [explainerType],
                relatedComponent: modelName,
              })
            : Promise.resolve([]),
        ]);
        const seen = new Set();
        return [...taskRelated, ...modelRelated]
          .filter((obj) => {
            if (seen.has(obj.name)) return false;
            seen.add(obj.name);
            return true;
          })
          .filter((obj) => !obj.name.startsWith("Fit"));
      };

      const [globalResponse, localResponse] = await Promise.all([
        fetchScope("GlobalExplainer"),
        fetchScope("LocalExplainer"),
      ]);
      setGlobalExplainers(globalResponse);
      setLocalExplainers(localResponse);
    } catch (error) {
      console.error("Error fetching explainers:", error);
      enqueueSnackbar(t("explainers:error.fetchExplainers"), {
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [taskName, modelName, enqueueSnackbar, t]);

  useEffect(() => {
    fetchExplainers();
  }, [fetchExplainers]);

  const query = searchQuery.trim().toLowerCase();
  const filteredGlobal = query
    ? globalExplainers.filter((expl) => matchesQuery(expl, query))
    : globalExplainers;
  const filteredLocal = query
    ? localExplainers.filter((expl) => matchesQuery(expl, query))
    : localExplainers;

  const renderSection = (title, explainers, scope) => (
    <Box component="section" sx={{ pb: 2 }}>
      <SectionHeader label={title} count={explainers.length} />
      {explainers.length === 0 ? (
        <Typography
          variant="subtitle2"
          sx={{ color: "text.secondary", px: 4, py: 1.5 }}
        >
          {searchQuery
            ? t("models:label.noExplainersMatchSearch")
            : t("models:label.noCompatibleExplainersFound")}
        </Typography>
      ) : (
        <Box
          component="ul"
          sx={{
            listStyle: "none",
            m: 0,
            px: 2,
            pt: 0.5,
            display: "flex",
            flexDirection: "column",
            gap: 0.5,
          }}
        >
          {explainers.map((explainer) => (
            <ModelListItem
              key={`${scope}-${explainer.name}`}
              model={explainer}
              draggable
              dragType="application/x-dashai-explainer"
              dragPayload={{ scope, name: explainer.name }}
              onClick={() =>
                openExplainerCreator({ scope, name: explainer.name })
              }
            />
          ))}
        </Box>
      )}
    </Box>
  );

  return (
    <SideBar>
      <RightBarHeader
        title={t("models:label.availableExplainers")}
        Icon={TipsAndUpdatesOutlinedIcon}
      />
      <RightBarSearch
        value={searchQuery}
        onChange={setSearchQuery}
        placeholder={t("explainers:label.searchExplainers")}
      />

      <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", py: 1.5 }}>
        {loading ? (
          <Box
            sx={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 2,
              px: 4,
              py: 6,
            }}
          >
            <LoadingMark />
            <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
              <LoadingText>{t("common:loading")}</LoadingText>
            </Typography>
          </Box>
        ) : (
          <>
            {renderSection(
              t("models:label.globalExplainers"),
              filteredGlobal,
              "global",
            )}
            {renderSection(
              t("models:label.localExplainers"),
              filteredLocal,
              "local",
            )}
          </>
        )}
      </Box>

      {explainerToCreate && (
        <InlineExplainerCreator
          open
          scope={explainerToCreate.scope}
          explainerConfig={{
            runId: run.id,
            runName: run.name,
            taskName,
            modelName,
          }}
          preselectedExplainer={explainerToCreate.name}
          explainerComponent={
            [...globalExplainers, ...localExplainers].find(
              (explainer) => explainer.name === explainerToCreate.name,
            ) ?? null
          }
          onCreated={onCreated}
          onCancel={closeExplainerCreator}
        />
      )}
    </SideBar>
  );
}

ExplainersSidebar.propTypes = {
  run: PropTypes.shape({
    id: PropTypes.number.isRequired,
    name: PropTypes.string,
    model_name: PropTypes.string,
  }).isRequired,
  session: PropTypes.shape({
    task_name: PropTypes.string,
  }),
  onCreated: PropTypes.func,
};
