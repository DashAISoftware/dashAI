import type { ComponentType, MutableRefObject } from "react";
import FormSchemaView from "../../shared/FormSchema";
import FormSchemaContainerView from "../../shared/FormSchemaContainer";
import InputWithDebounceView from "../../shared/InputWithDebounce";

export interface FormikHandle {
  values?: Record<string, unknown>;
  errors?: Record<string, unknown>;
}

export const FormSchema = FormSchemaView as unknown as ComponentType<{
  autoSave?: boolean;
  model: string;
  formSubmitRef: MutableRefObject<FormikHandle | null>;
  setError?: (hasError: boolean) => void;
  initialValues?: Record<string, unknown>;
  onValuesChange?: () => void;
  showBorder?: boolean;
}>;

export const FormSchemaContainer =
  FormSchemaContainerView as unknown as ComponentType<{
    children: React.ReactNode;
  }>;

export const InputWithDebounce =
  InputWithDebounceView as unknown as ComponentType<{
    name: string;
    value: number | string;
    onChange: (value: string) => void;
    type?: string;
    variant?: string;
    size?: string;
    fullWidth?: boolean;
    slotProps?: object;
  }>;
