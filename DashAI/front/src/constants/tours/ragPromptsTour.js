import { Trans } from "react-i18next";

const step = (i18nKey, target, placement, extra = {}) => ({
  target,
  content: (
    <Trans i18nKey={`ragPromptsTour:${i18nKey}`}>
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

export const ragPromptsTourSteps = [
  step("intro", "body", "center"),
  step("new", '[data-tour="rag-prompts-new"]', "bottom"),
  step("filters", '[data-tour="rag-prompts-filters"]', "bottom"),
  step("table", '[data-tour="rag-prompts-table"]', "top"),
  step("details", '[data-tour="rag-prompts-details"]', "left"),
];

export const ragPromptsTourConfig = {
  continuous: true,
  showProgress: true,
  showSkipButton: true,
  showBackButton: true,
  disableOverlayClose: true,
  disableCloseOnEsc: false,
};
