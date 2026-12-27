import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useTranslation } from "react-i18next";
import { useSessions } from "../../hooks/generative/useSessions";
import { getComponents } from "../../api/component";
import { componentLabel } from "./utils";
const GenerativeContext = createContext(null);

export const useGenerative = () => useContext(GenerativeContext);

/**
 * Provides the session list and task metadata for a generative module view.
 *
 * @param {object} props
 * @param {JSX.Element} props.children
 * @param {object} [props.sessionFilter] - Which sessions this subtree owns.
 *   Unset lists every session, so a workflow with its own entry point is
 *   still reachable from the module. A dedicated entry point passes its own
 *   workflow to scope its views to it.
 */
export function GenerativeProvider({ children, sessionFilter }) {
  const { t, i18n } = useTranslation(["generative", "common"]);

  const {
    selectedSessionId,
    setSelectedSessionId,
    tasks,
    setTasks,
    workflows,
    selectedTaskName,
    setSelectedTaskName,
    selectedWorkflowName,
    setSelectedWorkflowName,
    selectedDisplayName,
    setSelectedDisplayName,
    sessions,
    setSessions,
    paramsVersion,
    setParamsVersion,
    fetchSessions,
    fetchTasks,
    fetchWorkflows,
    deleteSessionById,
    deleteSessionsByIds,
    editSession,
  } = useSessions({ t, sessionFilter });
  const [stepIndex, setStepIndex] = useState(0);
  const [openSections, setOpenSections] = useState({});
  const [models, setModels] = useState([]);

  useEffect(() => {
    fetchSessions();
  }, [fetchSessions]);

  useEffect(() => {
    fetchTasks();
    fetchWorkflows();
    let cancelled = false;
    getComponents({ selectTypes: ["GenerativeModel"] })
      .then((data) => {
        if (!cancelled) setModels(Array.isArray(data) ? data : []);
      })
      .catch((error) => console.error("Failed to fetch models:", error));
    return () => {
      cancelled = true;
    };
  }, [i18n.language]);

  const modelsByName = useMemo(
    () => new Map(models.map((model) => [model.name, model])),
    [models],
  );

  const modelLabel = useCallback(
    (name) => (name ? componentLabel(modelsByName.get(name), name) : ""),
    [modelsByName],
  );

  const value = {
    selectedSessionId,
    setSelectedSessionId,
    tasks,
    setTasks,
    workflows,
    selectedTaskName,
    setSelectedTaskName,
    selectedWorkflowName,
    setSelectedWorkflowName,
    selectedDisplayName,
    setSelectedDisplayName,
    sessions,
    setSessions,
    paramsVersion,
    setParamsVersion,
    fetchSessions,
    fetchTasks,
    fetchWorkflows,
    stepIndex,
    setStepIndex,
    openSections,
    setOpenSections,
    models,
    modelLabel,
    deleteSessionById,
    deleteSessionsByIds,
    editSession,
  };

  return (
    <GenerativeContext.Provider value={value}>
      {children}
    </GenerativeContext.Provider>
  );
}
