import { useEffect } from "react";
import { useModels as useModelsJs } from "../ModelsContext";
import AppliedConvertersView, {
  type PreprocessingStructure,
  type SessionStep,
} from "./AppliedConvertersView";
import SessionConvertersBar from "./SessionConvertersBar";
import usePreprocessingStructureJs from "./usePreprocessingStructure";

interface SessionDraft {
  task_name?: string;
  column_roles_stage1?: Record<string, string[]>;
  preprocessing?: SessionStep[];
  [key: string]: unknown;
}

interface PreprocessingStepProps {
  newExp: SessionDraft;
  setNewExp: (next: SessionDraft) => void;
  setNextEnabled: (enabled: boolean) => void;
  dataset: { id: number; name: string; file_path?: string } | null;
  datasetTypes?: Record<string, unknown>;
}

const useModels = useModelsJs as unknown as () => {
  setSessionRightContent: (content: unknown) => void;
};

const usePreprocessingStructure =
  usePreprocessingStructureJs as unknown as (args: {
    datasetId?: number;
    taskName?: string;
    columnRoles: Record<string, string[]>;
    steps?: SessionStep[];
  }) => {
    structure: PreprocessingStructure | null;
    loading: boolean;
    error: unknown;
  };

export default function PreprocessingStep({
  newExp,
  setNewExp,
  setNextEnabled,
  dataset,
  datasetTypes,
}: PreprocessingStepProps) {
  const { setSessionRightContent } = useModels();
  const { structure, loading, error } = usePreprocessingStructure({
    datasetId: dataset?.id,
    taskName: newExp.task_name,
    columnRoles: newExp.column_roles_stage1 || {},
    steps: newExp.preprocessing,
  });

  useEffect(() => {
    setNextEnabled(Boolean(structure?.valid) && !loading && !error);
  }, [structure, loading, error, setNextEnabled]);

  useEffect(() => {
    setSessionRightContent(
      <SessionConvertersBar
        newExp={newExp}
        setNewExp={setNewExp}
        dataset={dataset}
        datasetTypes={datasetTypes}
        structure={structure}
      />,
    );
    return () => setSessionRightContent(null);
  }, [newExp, setNewExp, dataset, datasetTypes, structure]);

  return (
    <AppliedConvertersView
      newExp={newExp}
      setNewExp={setNewExp}
      structure={structure}
      structureError={error}
    />
  );
}
