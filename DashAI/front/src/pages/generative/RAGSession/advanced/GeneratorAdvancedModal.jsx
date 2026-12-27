import { useState } from "react";
import { useTranslation } from "react-i18next";
import DashButton from "../../../../components/shared/DashButton";
import { FormSchemaProvider } from "../../../../contexts/schema";
import GeneratorConfigurationStep from "./GeneratorConfigurationStep";
import RAGAdvancedDialog from "../../../../components/shared/RAGAdvancedDialog";

/**
 * Full-screen modal dialog for advanced generator (LLM) configuration.
 * Wraps GeneratorConfigurationStep in the shared RAG advanced dialog shell.
 *
 * @param {object} props
 * @param {boolean} props.open - Whether the dialog is open.
 * @param {function} props.onClose - Callback to close the dialog.
 * @param {object} [props.generatorModel] - The current generator model { component, params }.
 * @param {function} props.setGeneratorModel - State setter for the generator model.
 * @returns {JSX.Element} The advanced generator modal.
 */
export default function GeneratorAdvancedModal({
  open,
  onClose,
  generatorModel,
  setGeneratorModel,
}) {
  const { t } = useTranslation(["generative"]);
  const [stepValid, setStepValid] = useState(false);

  return (
    <RAGAdvancedDialog
      open={open}
      onClose={onClose}
      title={t("generative:rag.advanced.generatorTitle")}
      actions={
        <>
          <DashButton onClick={onClose}>
            {t("generative:rag.advanced.close")}
          </DashButton>
          <DashButton tone="primary" onClick={onClose} disabled={!stepValid}>
            {t("generative:rag.advanced.done")}
          </DashButton>
        </>
      }
    >
      <FormSchemaProvider
        key={`generator-advanced-${generatorModel?.component}`}
      >
        <GeneratorConfigurationStep
          generatorModel={generatorModel}
          setGeneratorModel={setGeneratorModel}
          setNextEnabled={setStepValid}
        />
      </FormSchemaProvider>
    </RAGAdvancedDialog>
  );
}
