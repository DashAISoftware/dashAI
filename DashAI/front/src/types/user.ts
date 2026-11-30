import type { IRoleSummary } from "./auth";

export interface IUserProjectSummary {
  id: number;
  name: string;
  role: IRoleSummary;
}

// An account as an administrator sees it (GET /v1/user/)
export interface IManagedUser {
  id: number;
  username: string;
  email: string;
  social_name: string;
  global_role: IRoleSummary;
  is_active: boolean;
  // The administration account: its role and access cannot change
  is_system: boolean;
  projects: IUserProjectSummary[];
  last_login: string | null;
  created: string;
}

export interface IUserAccessChange {
  global_role_uid?: string;
  is_active?: boolean;
}

// A permission of the catalog (GET /v1/role/permissions)
export interface IPermission {
  uid: string;
  name: string;
  // Groups permissions in the UI ("Datos", "Modelos", "Instancia", ...)
  category: string;
  // Instance permissions only make sense in a global role
  instance: boolean;
}

export interface IRole {
  uid: string;
  name: string;
  description: string | null;
  scope: "global" | "project";
  is_system: boolean;
  permissions: string[];
}
