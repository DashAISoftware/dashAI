import type { ComponentType, ReactNode } from "react";
import DescriptionTextView from "../shared/DescriptionText";
import ComponentDownloadControlView from "../models/model/ComponentDownloadControl";
import CredentialsDialogView from "../credentials/CredentialsDialog";
import {
  getComponentCredentialState as credentialState,
  useCredentialStatuses as credentialStatuses,
  credentialToFocus as focusCredential,
} from "../credentials/credentialStatus";

export interface PickableComponent {
  name: string;
  display_name?: string;
  description?: string;
  type?: string;
  schema?: { description?: string; tags?: string[] } & Record<string, unknown>;
  metadata?: {
    tags?: string[];
    requires_download?: boolean;
    supported_extensions?: string[];
    category?: string;
  } & Record<string, unknown>;
  downloaded?: boolean;
  [key: string]: unknown;
}

export interface CredentialState {
  optionalCredentials: string[];
  locked: boolean;
  requiredPlatforms: string;
  optionalPlatforms: string;
}

export const DescriptionText = DescriptionTextView as unknown as ComponentType<{
  text: string;
}>;

export const ComponentDownloadControl =
  ComponentDownloadControlView as unknown as ComponentType<{
    component: PickableComponent;
    onStatusChange?: (isDownloaded: boolean) => void;
  }>;

export const CredentialsDialog =
  CredentialsDialogView as unknown as ComponentType<{
    open: boolean;
    onClose: () => void;
    focusName?: string | null;
  }>;

export const credentialToFocus = focusCredential as unknown as (
  component: PickableComponent | null | undefined,
) => string | null;

export const getComponentCredentialState = credentialState as unknown as (
  component: PickableComponent,
  statuses: Record<string, boolean>,
  loaded: boolean,
) => CredentialState;

export const useCredentialStatuses = credentialStatuses as unknown as () => {
  statuses: Record<string, boolean>;
  loaded: boolean;
};

export interface DetailsSection {
  title: string;
  content: ReactNode;
}
