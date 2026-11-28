import type { IRoleSummary } from "./auth";

export type RequestStatus = "pending" | "approved" | "rejected" | "cancelled";

export interface IPersonSummary {
  id: number;
  username: string;
  social_name: string;
}

// A request for a role in a project (GET /v1/request/mine and /v1/request/)
export interface IProjectRequest {
  id: number;
  project: { id: number; name: string };
  requester: IPersonSummary;
  role: IRoleSummary;
  // What the requested role allows, so the reviewer sees what they grant
  role_permissions: string[];
  // The requester's role in the project now; null if not a member
  current_role: IRoleSummary | null;
  reason: string;
  status: RequestStatus;
  reviewer: IPersonSummary | null;
  review_note: string | null;
  reviewed_at: string | null;
  created: string;
  // Whether the current user can approve or reject it now
  can_decide: boolean;
}
