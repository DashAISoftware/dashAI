import type { MutableRefObject } from "react";
import { Box } from "@mui/material";
import TuneIcon from "@mui/icons-material/Tune";
import { useTranslation } from "react-i18next";
import SideBar from "../../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../../threeSectionLayout/panelContainers/RightBarHeader";
import {
  FormSchema,
  FormSchemaContainer,
  type FormikHandle,
} from "../datasetCreation/formParts";

interface DocumentLoaderConfigBarProps {
  loaderName: string;
  formSubmitRef: MutableRefObject<FormikHandle | null>;
  setError: (hasError: boolean) => void;
}

export default function DocumentLoaderConfigBar({
  loaderName,
  formSubmitRef,
  setError,
}: DocumentLoaderConfigBarProps) {
  const { t } = useTranslation(["datasets"]);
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
          title={t("datasets:document.loaderConfiguration")}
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
          <FormSchemaContainer>
            <FormSchema
              autoSave
              model={loaderName}
              formSubmitRef={formSubmitRef}
              setError={setError}
              initialValues={{}}
              showBorder={false}
            />
          </FormSchemaContainer>
        </Box>
      </Box>
    </SideBar>
  );
}
