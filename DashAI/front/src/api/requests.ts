import api from "./api";
import type { IProjectRequest, RequestStatus } from "../types/request";

const requestEndpoint = "/v1/request";

export const getMyRequests = async (): Promise<IProjectRequest[]> => {
  const response = await api.get<IProjectRequest[]>(`${requestEndpoint}/mine`);
  return response.data;
};

// Ask for a role in a project, to join it or to change the current role
export const createRequest = async (
  projectId: number,
  roleUid: string,
  reason: string,
): Promise<IProjectRequest> => {
  const response = await api.post<IProjectRequest>(`${requestEndpoint}/`, {
    project_id: projectId,
    role_uid: roleUid,
    reason,
  });
  return response.data;
};

export const cancelRequest = async (
  requestId: number,
): Promise<IProjectRequest> => {
  const response = await api.post<IProjectRequest>(
    `${requestEndpoint}/${requestId}/cancel`,
  );
  return response.data;
};

// The requests the current user reviews: those of the projects they manage,
// or every one for instance reviewers
export const getRequestQueue = async (
  status?: RequestStatus,
): Promise<IProjectRequest[]> => {
  const response = await api.get<IProjectRequest[]>(`${requestEndpoint}/`, {
    params: status ? { status } : undefined,
  });
  return response.data;
};

export const decideRequest = async (
  requestId: number,
  decision: "approve" | "reject",
  note?: string,
): Promise<IProjectRequest> => {
  const response = await api.post<IProjectRequest>(
    `${requestEndpoint}/${requestId}/${decision}`,
    { note: note || null },
  );
  return response.data;
};
