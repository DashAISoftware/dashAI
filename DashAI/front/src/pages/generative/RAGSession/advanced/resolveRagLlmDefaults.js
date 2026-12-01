import { getComponents } from "../../../../api/component";
import { resolveDefaults } from "../../../../utils/schema";
import { LLM_MODEL_KEY } from "../../../../constants/rag";

/**
 * The only LLM parameter RAG sets on its helper stages.
 *
 * Kept in sync with `merge_rag_helper_llm_params()` in
 * `DashAI/back/models/RAG/RAG_defaults.py`. Every other value, the device
 * included, comes from the selected model's own schema, so the device is the
 * one the user picks or the default of the model's device enum.
 */
const RAG_HELPER_LLM_KEYS = ["temperature"];

/**
 * Resolve the seed values for a RAG stage's nested helper LLM.
 *
 * The LLM's own schema gives every default except the temperature: the query
 * transformation stage and the agentic retrievers emit structured function
 * calls, so they sample at the helper temperature the owning component
 * declares in its `llm_model` placeholder. Only `RAG_HELPER_LLM_KEYS` are
 * copied from that placeholder, and only when the selected LLM declares them.
 *
 * @param {string} ownerComponent - Registered name of the stage component that
 *   declares the `llm_model` field (a transformer or a retriever).
 * @param {string} llmComponent - Registered name of the selected LLM.
 * @returns {Promise<object>} The LLM's schema defaults with the helper
 *   temperature applied on top.
 * @throws {Error} When the owner component cannot be read, so a stage is never
 *   seeded without the helper temperature it declares.
 */
export async function resolveRagLlmDefaults(ownerComponent, llmComponent) {
  const defaults = await resolveDefaults(llmComponent, { throwOnError: true });
  if (!ownerComponent) return defaults;

  const response = await getComponents({ model: ownerComponent });
  const owner = Array.isArray(response) ? response[0] : response;
  if (!owner) {
    throw new Error(`The component ${ownerComponent} was not found.`);
  }
  const placeholderParams =
    owner.schema?.properties?.[LLM_MODEL_KEY]?.placeholder?.params ?? {};
  const helperParams = {};
  for (const key of RAG_HELPER_LLM_KEYS) {
    const ownerDeclaresKey = Object.prototype.hasOwnProperty.call(
      placeholderParams,
      key,
    );
    const modelDeclaresKey = Object.prototype.hasOwnProperty.call(
      defaults,
      key,
    );
    if (ownerDeclaresKey && modelDeclaresKey) {
      helperParams[key] = placeholderParams[key];
    }
  }
  return { ...defaults, ...helperParams };
}
