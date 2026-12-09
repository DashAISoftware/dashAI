import { Trans } from "react-i18next";

const step = (i18nKey, target, placement, extra = {}) => ({
  target,
  content: (
    <Trans i18nKey={`ragCreateTour:${i18nKey}`}>
      <div>
        <h3></h3>
        <p></p>
      </div>
    </Trans>
  ),
  placement,
  disableBeacon: true,
  ...extra,
});

export const ragCreateTourSteps = [
  step("intro", "body", "center"),
  step("name", '[data-tour="rag-session-name"]', "bottom"),
  step("model", '[data-tour="rag-model-selector"]', "top", {
    maxWidth: "320px",
  }),
  step("details", '[data-tour="rag-model-details"]', "left", {
    maxWidth: "320px",
  }),
  step("prompts", '[data-tour="rag-prompt-library"]', "top"),
  step("create", '[data-tour="rag-create-button"]', "top"),
  step("sessions", '[data-tour="sessions-left-panel"]', "right"),
];

export const ragCreateTourConfig = {
  continuous: true,
  showProgress: true,
  showSkipButton: true,
  showBackButton: true,
  disableOverlayClose: true,
  disableCloseOnEsc: false,
};
