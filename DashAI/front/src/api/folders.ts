import api from "./api";
import { getCurrentProjectId, requireProjectParams } from "./projects";
import type { IFolder } from "../types/folder";

export type { IFolder };

const folderEndpoint = "/v1/folder";

// Universal folders and, inside a project, the project's own, as datasets
export const getFolders = async (): Promise<IFolder[]> => {
  const projectId = getCurrentProjectId();
  const response = await api.get<IFolder[]>(`${folderEndpoint}/`, {
    params: projectId === null ? {} : { project_id: projectId },
  });
  return response.data;
};

// New folders always go to the current project
export const createFolder = async (name: string): Promise<IFolder> => {
  const response = await api.post<IFolder>(
    `${folderEndpoint}/`,
    { name },
    { params: requireProjectParams("crear carpetas") },
  );
  return response.data;
};

export const updateFolder = async (
  id: number,
  name: string,
): Promise<IFolder> => {
  const response = await api.patch<IFolder>(`${folderEndpoint}/${id}`, {
    name,
  });
  return response.data;
};

export const deleteFolder = async (id: number): Promise<void> => {
  await api.delete(`${folderEndpoint}/${id}`);
};
