import { useState } from "react";
import { Box } from "@mui/material";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import { useTranslation } from "react-i18next";
import { getDateLocale } from "../../utils/localize";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import SegmentedControl from "../shared/SegmentedControl";
import ModelConfigurationContent from "./ModelConfigurationContent";
import SessionInfoContent from "./SessionInfoContent";
import { InfoGrid, InfoHeading } from "./session/InfoSheet";
import {
  runDuration,
  type SessionModel,
  type SessionRun,
  type SessionShape,
} from "./session/runTypes";
import type { ModelTask, ModelsDataset } from "./modelsTypes";

interface RunInfoSidebarProps {
  run: SessionRun;
  model?: SessionModel | null;
  datasetName?: string | null;
  session: SessionShape | null;
  datasets?: ModelsDataset[];
  tasks?: ModelTask[];
}

const formatCreated = (value: string | undefined, locale: string) => {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleString(locale, {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
};

export default function RunInfoSidebar({
  run,
  model,
  datasetName,
  session,
  datasets = [],
  tasks = [],
}: RunInfoSidebarProps) {
  const { t, i18n } = useTranslation(["models", "common"]);
  const [tab, setTab] = useState<"model" | "session">("model");

  const unknown = t("common:unknown");
  const metadata = [
    {
      key: "model",
      label: t("common:model"),
      value: model?.display_name || run.model_name,
    },
    {
      key: "dataset",
      label: t("common:associatedDataset"),
      value: datasetName || unknown,
      truncate: true,
    },
    {
      key: "created",
      label: t("common:createdAt"),
      value:
        formatCreated(run.created, getDateLocale(i18n.language)) || unknown,
    },
    {
      key: "duration",
      label: t("common:duration"),
      value: runDuration(run) || unknown,
      mono: Boolean(runDuration(run)),
    },
  ];

  return (
    <SideBar>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          width: "100%",
          overflow: "hidden",
        }}
      >
        <RightBarHeader
          title={t("models:label.configuration")}
          Icon={TuneRoundedIcon}
        />
        <Box sx={{ px: 3, pt: 3, flexShrink: 0 }}>
          <SegmentedControl
            ariaLabel={t("models:label.configuration")}
            value={tab}
            onChange={(value) => setTab(value as "model" | "session")}
            options={[
              { value: "model", label: t("common:model") },
              { value: "session", label: t("common:session") },
            ]}
          />
        </Box>
        <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", px: 3, py: 4 }}>
          {tab === "model" ? (
            <Box sx={{ display: "flex", flexDirection: "column", gap: 5 }}>
              <Box component="section">
                <InfoHeading>{t("common:metadata")}</InfoHeading>
                <InfoGrid cells={metadata} minCellWidth={108} />
              </Box>
              <ModelConfigurationContent run={run} model={model} />
            </Box>
          ) : (
            <SessionInfoContent
              session={session}
              datasets={datasets}
              tasks={tasks}
              variant="bar"
            />
          )}
        </Box>
      </Box>
    </SideBar>
  );
}
