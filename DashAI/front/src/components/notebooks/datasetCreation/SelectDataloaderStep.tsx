import { Box, Stack } from "@mui/material";
import { useTranslation } from "react-i18next";
import ComponentSelector from "../../custom/ComponentSelector";
import StepperNavigationFooter from "../../shared/StepperNavigationFooter";
import { useTourContext } from "../../tour/TourProvider";
import { useModelDownloadGate } from "../../models/model/ComponentDownloadControl";
import type { PickableComponent } from "../../custom/componentTypes";
import LoadingMark from "../../shared/logo/LoadingMark";

interface TourHandle {
  run?: boolean;
  steps?: { target?: string }[];
  stepIndex?: number;
  nextStep?: () => void;
}

interface SelectDataloaderStepProps {
  goToNextStep: () => void;
  goToPrevStep: () => void;
  selectedDataloader?: PickableComponent | null;
  setSelectedDataloader: (loader: PickableComponent) => void;
  dataloaders?: PickableComponent[];
  loadingDataloaders?: boolean;
  onDownloadChange?:
    ((loader: PickableComponent, isDownloaded: boolean) => void) | null;
}

const useDownloadGate = useModelDownloadGate as unknown as (
  model: PickableComponent | null | undefined,
  name: string,
) => { modelNotDownloaded: boolean };

export default function SelectDataloaderStep({
  goToNextStep,
  goToPrevStep,
  selectedDataloader,
  setSelectedDataloader,
  dataloaders = [],
  loadingDataloaders = false,
  onDownloadChange = null,
}: SelectDataloaderStepProps) {
  const tourContext = useTourContext() as unknown as TourHandle | null;
  const { t } = useTranslation(["datasets", "common"]);
  const { modelNotDownloaded } = useDownloadGate(
    selectedDataloader,
    selectedDataloader?.name ?? "",
  );

  const handleNext = () => {
    goToNextStep();
    if (tourContext?.run) {
      const observer = new MutationObserver(() => {
        if (document.querySelector('[data-tour="upload-area"]')) {
          observer.disconnect();
          tourContext.nextStep?.();
        }
      });
      observer.observe(document.body, { childList: true, subtree: true });
    }
  };

  return (
    <Stack sx={{ height: "100%", minHeight: 0, flex: 1 }} spacing={4}>
      <Box sx={{ flex: 1, minHeight: 0 }}>
        {loadingDataloaders ? (
          <Box
            role="status"
            sx={{
              height: "100%",
              minHeight: 240,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <LoadingMark />
          </Box>
        ) : (
          <ComponentSelector
            components={dataloaders.map((loader) => ({
              ...loader,
              category: loader.metadata?.category,
            }))}
            categoryKey="category"
            countKey="loadersAvailable"
            selected={selectedDataloader || null}
            onDownloadChange={onDownloadChange}
            onSelect={(item) => {
              setSelectedDataloader(item);
              const currentTarget =
                tourContext?.steps?.[tourContext?.stepIndex ?? 0]?.target;
              if (
                tourContext?.run &&
                currentTarget === '[data-tour="csv-dataloader-option"]' &&
                item?.name?.toLowerCase().includes("csv")
              ) {
                tourContext.nextStep?.();
              }
            }}
            searchPlaceholder={t("datasets:searchDataloaders")}
            tourDataFor={tourContext?.run ? "csv-dataloader-option" : null}
          />
        )}
      </Box>
      <StepperNavigationFooter
        bottomGap
        onBack={goToPrevStep}
        onNext={handleNext}
        nextDisabled={!selectedDataloader?.name || modelNotDownloaded}
        nextDataTour={
          tourContext?.run ? "dataloader-step-next-button" : undefined
        }
      />
    </Stack>
  );
}
