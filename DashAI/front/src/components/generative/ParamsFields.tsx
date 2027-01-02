import type { ComponentType } from "react";
import { Box } from "@mui/material";
import type { FormikProps } from "formik";
import FormSchemaRenderFieldsJs from "../shared/FormSchemaRenderFields";

type ParamsFormik = FormikProps<Record<string, unknown>>;

const FormSchemaRenderFields =
  FormSchemaRenderFieldsJs as unknown as ComponentType<{
    component?: string;
    modelSchema: Record<string, unknown>;
    formik: ParamsFormik;
    autoSave?: boolean;
    handleUpdateSchema?: (values: Record<string, unknown>) => void;
    onFormSubmit?: () => void;
    setError?: (error: unknown) => void;
    errorsMessage?: Record<string, unknown>;
    spacing?: number;
  }>;

interface ParamsFieldsProps {
  /** The model whose parameters these are. */
  component?: string;
  properties: Record<string, unknown>;
  formik: ParamsFormik;
}

export default function ParamsFields({
  component,
  properties,
  formik,
}: ParamsFieldsProps) {
  return (
    <Box sx={{ px: 3, pt: 3 }}>
      <FormSchemaRenderFields
        component={component}
        modelSchema={properties}
        formik={formik}
        autoSave={false}
        handleUpdateSchema={(values) =>
          formik.setValues((previous) => ({ ...previous, ...values }))
        }
        onFormSubmit={formik.handleSubmit}
        setError={(error) => console.error(error)}
        errorsMessage={(formik.errors ?? {}) as Record<string, unknown>}
        spacing={2}
      />
    </Box>
  );
}
