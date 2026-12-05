import api from "./api";
import type {
  IDiscoverProject,
  IOverseenProject,
  IProject,
  IProjectMember,
  IProjectUpdate,
} from "../types/project";

const projectEndpoint = "/v1/project";

// The project the user is working in. Set by the ProjectProvider and read by
// the calls of project-scoped resources (datasets and their folders, model
// and generative sessions, notebooks), so the views that make those calls do
// not need to pass it around
let currentProjectId: number | null = null;

export const setCurrentProjectId = (projectId: number | null): void => {
  currentProjectId = projectId;
};

export const getCurrentProjectId = (): number | null => currentProjectId;

// Query params for calls that need the current project, such as creating a
// resource in it. `action` completes the error shown when there is none
export const requireProjectParams = (
  action: string,
): { project_id: number } => {
  const projectId = getCurrentProjectId();
  if (projectId === null) {
    throw new Error(`Selecciona un proyecto para ${action}.`);
  }
  return { project_id: projectId };
};

export const getMyProjects = async (): Promise<IProject[]> => {
  const response = await api.get<IProject[]>(`${projectEndpoint}/`);
  return response.data;
};

// Active projects the user is not in, to ask to join them
export const getDiscoverProjects = async (): Promise<IDiscoverProject[]> => {
  const response = await api.get<IDiscoverProject[]>(
    `${projectEndpoint}/discover`,
  );
  return response.data;
};

export const createProject = async (
  name: string,
  description?: string,
): Promise<IProject> => {
  const response = await api.post<IProject>(`${projectEndpoint}/`, {
    name,
    description,
  });
  return response.data;
};

export const getProject = async (projectId: number): Promise<IProject> => {
  const response = await api.get<IProject>(`${projectEndpoint}/${projectId}`);
  return response.data;
};

export const updateProject = async (
  projectId: number,
  changes: IProjectUpdate,
): Promise<IProject> => {
  const response = await api.patch<IProject>(
    `${projectEndpoint}/${projectId}`,
    changes,
  );
  return response.data;
};

// Administration: every project of the instance, archived ones included
export const getAllProjects = async (): Promise<IOverseenProject[]> => {
  const response = await api.get<IOverseenProject[]>(`${projectEndpoint}/all`);
  return response.data;
};

export const setProjectArchived = async (
  projectId: number,
  archived: boolean,
): Promise<IOverseenProject> => {
  const action = archived ? "archive" : "restore";
  const response = await api.post<IOverseenProject>(
    `${projectEndpoint}/${projectId}/${action}`,
  );
  return response.data;
};

export const getMembers = async (
  projectId: number,
): Promise<IProjectMember[]> => {
  const response = await api.get<IProjectMember[]>(
    `${projectEndpoint}/${projectId}/members`,
  );
  return response.data;
};

export const addMember = async (
  projectId: number,
  username: string,
  roleUid: string,
): Promise<IProjectMember> => {
  const response = await api.post<IProjectMember>(
    `${projectEndpoint}/${projectId}/members`,
    { username, role_uid: roleUid },
  );
  return response.data;
};

export const changeMemberRole = async (
  projectId: number,
  userId: number,
  roleUid: string,
): Promise<IProjectMember> => {
  const response = await api.patch<IProjectMember>(
    `${projectEndpoint}/${projectId}/members/${userId}`,
    { role_uid: roleUid },
  );
  return response.data;
};

export const removeMember = async (
  projectId: number,
  userId: number,
): Promise<void> => {
  await api.delete(`${projectEndpoint}/${projectId}/members/${userId}`);
};
