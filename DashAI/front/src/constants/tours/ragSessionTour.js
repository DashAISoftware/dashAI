import { Trans } from "react-i18next";

/**
 * A step of the RAG session tour.
 *
 * `section` names the configuration section the step explains. The panel opens
 * it while the step is current, so a target inside a section is on screen
 * when the tooltip arrives.
 *
 * @param {string} i18nKey - Key in the `ragSessionTour` namespace.
 * @param {string} target - CSS selector of the highlighted element.
 * @param {string} placement - Side of the target the tooltip sits on.
 * @param {object} [extra] - Further step options, `section` included.
 * @returns {object} The step.
 */
const step = (i18nKey, target, placement, extra = {}) => ({
  target,
  content: (
    <Trans i18nKey={`ragSessionTour:${i18nKey}`}>
      <div>
        <h3></h3>
        <p></p>
      </div>
    </Trans>
  ),
  placement,
  disableBeacon: true,
  maxWidth: "320px",
  ...extra,
});

export const RAG_TOUR_SECTIONS = {
  CHUNKING: "chunking_model",
  QUERY_TRANSFORMATION: "query_transformation",
  RETRIEVER: "retriever_model",
  GENERATION: "generation_model",
  PROMPT: "prompt",
};

const sectionTarget = (section) => `[data-tour="rag-section-${section}"]`;

export const ragSessionTourSteps = [
  step("intro", "body", "center"),
  step("documents", '[data-tour="rag-documents"]', "right"),
  step("configPanel", '[data-tour="parameters-right-panel"]', "left"),
  step("chunking", sectionTarget(RAG_TOUR_SECTIONS.CHUNKING), "left", {
    section: RAG_TOUR_SECTIONS.CHUNKING,
  }),
  step(
    "queryTransformation",
    sectionTarget(RAG_TOUR_SECTIONS.QUERY_TRANSFORMATION),
    "left",
    { section: RAG_TOUR_SECTIONS.QUERY_TRANSFORMATION },
  ),
  step("retrieval", sectionTarget(RAG_TOUR_SECTIONS.RETRIEVER), "left", {
    section: RAG_TOUR_SECTIONS.RETRIEVER,
  }),
  step("presets", '[data-tour="rag-retrieval-presets"]', "left", {
    section: RAG_TOUR_SECTIONS.RETRIEVER,
  }),
  step("topK", '[data-tour="rag-top-k"]', "left", {
    section: RAG_TOUR_SECTIONS.RETRIEVER,
  }),
  step("advanced", '[data-tour="rag-retrieval-advanced"]', "left", {
    section: RAG_TOUR_SECTIONS.RETRIEVER,
  }),
  step("generation", sectionTarget(RAG_TOUR_SECTIONS.GENERATION), "left", {
    section: RAG_TOUR_SECTIONS.GENERATION,
  }),
  step("prompt", sectionTarget(RAG_TOUR_SECTIONS.PROMPT), "left", {
    section: RAG_TOUR_SECTIONS.PROMPT,
  }),
  step("chat", '[data-tour="chat-input"]', "top"),
];

export const ragSessionTourConfig = {
  continuous: true,
  showProgress: true,
  showSkipButton: true,
  showBackButton: true,
  disableOverlayClose: true,
  disableCloseOnEsc: false,
};
