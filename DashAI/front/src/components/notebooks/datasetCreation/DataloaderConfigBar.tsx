import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type MutableRefObject,
} from "react";
import { Box, Stack, Switch, Typography } from "@mui/material";
import TuneIcon from "@mui/icons-material/Tune";
import { useTranslation } from "react-i18next";
import FormSchemaFieldCard from "../../shared/FormSchemaFieldCard";
import SideBar from "../../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../../threeSectionLayout/panelContainers/RightBarHeader";
import RightBarEmpty from "../../threeSectionLayout/panelContainers/RightBarEmpty";
import { getComponents } from "../../../api/component";
import {
  FormSchema,
  FormSchemaContainer,
  InputWithDebounce,
  type FormikHandle,
} from "./formParts";

interface DataloaderConfigBarProps {
  selectedDataloader?: string;
  formSubmitRef: MutableRefObject<FormikHandle | null>;
  setError?: (hasError: boolean) => void;
  onValuesChange?: (values: Record<string, unknown>) => void;
  computeMetadata?: boolean;
  onComputeMetadataChange?: (value: boolean) => void;
}

export default function DataloaderConfigBar({
  selectedDataloader,
  formSubmitRef,
  setError,
  onValuesChange,
  computeMetadata = true,
  onComputeMetadataChange,
}: DataloaderConfigBarProps) {
  const { t } = useTranslation(["common", "datasets"]);
  const [inferenceRows, setInferenceRows] = useState(1000);
  const [supportsNativeTypes, setSupportsNativeTypes] = useState(false);
  const [useNativeTypes, setUseNativeTypes] = useState(false);
  const schemaValuesRef = useRef<Record<string, unknown>>({});
  const showInferenceRows = selectedDataloader !== "ImageDataLoader";

  useEffect(() => {
    let cancelled = false;
    setUseNativeTypes(false);
    if (!selectedDataloader) {
      setSupportsNativeTypes(false);
      return () => {
        cancelled = true;
      };
    }
    getComponents({ model: selectedDataloader } as never)
      .then((components: unknown) => {
        if (cancelled) return;
        const component = (
          Array.isArray(components) ? components[0] : components
        ) as { metadata?: { supports_native_types?: boolean } } | undefined;
        const flag = Boolean(component?.metadata?.supports_native_types);
        setSupportsNativeTypes(flag);
        if (flag) {
          setUseNativeTypes(true);
          onValuesChange?.({
            ...schemaValuesRef.current,
            inference_rows: inferenceRows,
            use_native_types: true,
          });
        }
      })
      .catch(() => {
        if (!cancelled) setSupportsNativeTypes(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedDataloader]);

  const handleSchemaValuesChange = useCallback(() => {
    const values = formSubmitRef?.current?.values || {};
    schemaValuesRef.current = values;
    onValuesChange?.({
      ...values,
      inference_rows: inferenceRows,
      use_native_types: useNativeTypes,
    });
  }, [formSubmitRef, inferenceRows, useNativeTypes, onValuesChange]);

  const handleInferenceRowsChange = useCallback(
    (value: string) => {
      const numeric = value ? Math.max(2, Number(value)) : 2;
      setInferenceRows(numeric);
      onValuesChange?.({
        ...schemaValuesRef.current,
        inference_rows: numeric,
        use_native_types: useNativeTypes,
      });
    },
    [onValuesChange, useNativeTypes],
  );

  const handleNativeTypesChange = useCallback(
    (event: ChangeEvent<HTMLInputElement>) => {
      const next = event.target.checked;
      setUseNativeTypes(next);
      onValuesChange?.({
        ...schemaValuesRef.current,
        inference_rows: inferenceRows,
        use_native_types: next,
      });
    },
    [onValuesChange, inferenceRows],
  );

  if (!selectedDataloader) {
    return (
      <SideBar>
        <Box
          sx={{
            display: "flex",
            flexDirection: "column",
            height: "100%",
            minHeight: 0,
          }}
        >
          <RightBarHeader
            title={t("datasets:label.dataloaderConfiguration")}
            Icon={TuneIcon}
          />
          <RightBarEmpty>
            {t("datasets:label.selectDataloaderToConfigure")}
          </RightBarEmpty>
        </Box>
      </SideBar>
    );
  }

  const switchRow = (
    checked: boolean,
    onChange: (event: ChangeEvent<HTMLInputElement>) => void,
    name: string,
    label: string,
  ) => (
    <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
      <Switch
        checked={checked}
        onChange={onChange}
        size="small"
        name={name}
        slotProps={{ input: { "aria-label": label } }}
      />
      <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
        {checked ? t("common:on") : t("common:off")}
      </Typography>
    </Box>
  );

  return (
    <SideBar data-tour="dataloader-config">
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <RightBarHeader
          title={t("datasets:label.dataloaderConfiguration")}
          Icon={TuneIcon}
        />
        <Box
          sx={{
            flex: 1,
            minHeight: 0,
            overflowY: "auto",
            px: 3.5,
            pt: 3.5,
            pb: 4,
          }}
        >
          {showInferenceRows && (
            <Stack spacing={3} sx={{ pb: 3 }}>
              {supportsNativeTypes && (
                <FormSchemaFieldCard
                  label={t("datasets:label.useNativeTypes")}
                  description={t("datasets:label.useNativeTypesDescription")}
                >
                  {switchRow(
                    useNativeTypes,
                    handleNativeTypesChange,
                    "use_native_types",
                    t("datasets:label.useNativeTypes"),
                  )}
                </FormSchemaFieldCard>
              )}
              <FormSchemaFieldCard
                label={t("datasets:computeMetadata.label")}
                description={t("datasets:computeMetadata.helper")}
              >
                {switchRow(
                  computeMetadata,
                  (event) => onComputeMetadataChange?.(event.target.checked),
                  "compute_metadata",
                  t("datasets:computeMetadata.label"),
                )}
              </FormSchemaFieldCard>
              <FormSchemaFieldCard
                label={t(
                  useNativeTypes
                    ? "datasets:label.previewRows"
                    : "datasets:label.inferenceRows",
                )}
                description={t(
                  useNativeTypes
                    ? "datasets:label.previewRowsDescription"
                    : "datasets:label.inferenceRowsDescription",
                )}
              >
                <InputWithDebounce
                  name="inference_rows"
                  value={inferenceRows}
                  onChange={handleInferenceRowsChange}
                  type="number"
                  variant="outlined"
                  size="small"
                  fullWidth
                  slotProps={{ input: { min: 2 } }}
                />
              </FormSchemaFieldCard>
            </Stack>
          )}
          <FormSchemaContainer>
            <FormSchema
              autoSave
              model={selectedDataloader}
              formSubmitRef={formSubmitRef}
              setError={setError}
              initialValues={{}}
              onValuesChange={handleSchemaValuesChange}
              showBorder={false}
            />
          </FormSchemaContainer>
        </Box>
      </Box>
    </SideBar>
  );
}
