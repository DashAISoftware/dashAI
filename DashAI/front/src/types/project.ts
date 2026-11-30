import type { IRoleSummary } from "./auth";
import type { IPersonSummary } from "./request";

export interface IProject {
  id: number;
  name: string;
  description: string | null;
  created: string;
  member_count: number;
  // Null for an administrator who is not a member
  my_role: IRoleSummary | null;
  my_permissions: string[];
}

// A project the user is not in (GET /v1/project/discover). Only what is
// needed to ask to join, never what is inside it
export interface IDiscoverProject {
  id: number;
  name: string;
  description: string | null;
  member_count: number;
  owners: IPersonSummary[];
  // The user's open request for this project, if any
  pending_request_id: number | null;
}

// A project as an administrator sees it (GET /v1/project/all)
export interface IOverseenProject {
  id: number;
  name: string;
  description: string | null;
  created: string;
  is_archived: boolean;
  member_count: number;
  owners: IPersonSummary[];
}

export interface IProjectUpdate {
  name?: string;
  // null or blank clears it
  description?: string | null;
}

export interface IProjectMember {
  user_id: number;
  username: string;
  social_name: string;
  role: IRoleSummary;
  joined: string;
}
