import api from "./api";
import type {
  IManagedUser,
  IPermission,
  IRole,
  IUserAccessChange,
} from "../types/user";

export const getUsers = async (): Promise<IManagedUser[]> => {
  const response = await api.get<IManagedUser[]>("/v1/user/");
  return response.data;
};

export const changeUserAccess = async (
  userId: number,
  changes: IUserAccessChange,
): Promise<IManagedUser> => {
  const response = await api.patch<IManagedUser>(`/v1/user/${userId}`, changes);
  return response.data;
};

export const getRoles = async (): Promise<IRole[]> => {
  const response = await api.get<IRole[]>("/v1/role/");
  return response.data;
};

export const getPermissions = async (): Promise<IPermission[]> => {
  const response = await api.get<IPermission[]>("/v1/role/permissions");
  return response.data;
};
