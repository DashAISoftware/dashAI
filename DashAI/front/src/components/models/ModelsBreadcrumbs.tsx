import { useLocation, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import BackCrumb, { type CrumbItem } from "../shared/BackCrumb";
import { useModels } from "./ModelsContext";
import {
  taskDisplayName,
  type ModelSession,
  type ModelTask,
  type ModelsDataset,
} from "./modelsTypes";

interface BreadcrumbContext {
  datasets: ModelsDataset[];
  sessions: ModelSession[];
  tasks: ModelTask[];
  runs: { id: number; name: string }[];
}

export default function ModelsBreadcrumbs() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const params = useParams();
  const { t } = useTranslation(["models", "common"]);
  const { datasets, sessions, tasks, runs } =
    useModels() as unknown as BreadcrumbContext;

  const root: CrumbItem = {
    label: t("common:models"),
    onClick: () => navigate("/app/models"),
  };

  const sessionName = () =>
    sessions.find((session) => session.id === Number(params.id))?.name ??
    t("common:session");

  const items = (): CrumbItem[] => {
    if (pathname.startsWith("/app/models/datasets/") && params.id) {
      const dataset = datasets.find((item) => item.id === Number(params.id));
      return dataset ? [root, { label: dataset.name }] : [root];
    }
    if (pathname.startsWith("/app/models/sessions/new/") && params.taskName) {
      const task = tasks.find((item) => item.name === params.taskName);
      return [root, { label: taskDisplayName(task, params.taskName) }];
    }
    if (pathname.includes("/model/") && params.id && params.runId) {
      const run = runs.find((item) => item.id === Number(params.runId));
      if (!run) return [root, { label: sessionName() }];
      return [
        root,
        {
          label: sessionName(),
          onClick: () => navigate(`/app/models/sessions/${params.id}`),
        },
        { label: run.name },
      ];
    }
    if (pathname.startsWith("/app/models/sessions/") && params.id) {
      return [root, { label: sessionName() }];
    }
    return [{ label: t("common:models") }];
  };

  return <BackCrumb items={items()} />;
}
