import api from "./api";
import type { IProcess } from "../types/process";

export const getProcessesBySessionId = async (
  sessionId: string,
): Promise<IProcess[]> => {
  const response = await api.get<IProcess[]>(
    `/v1/generative-process/session/${sessionId}`,
  );
  return response.data;
};

export const getProcessById = async (processId: string): Promise<IProcess> => {
  const response = await api.get<IProcess>(
    `/v1/generative-process/${processId}`,
  );
  return response.data;
};

export const deleteProcessById = async (processId: string): Promise<void> => {
  await api.delete(`/v1/generative-process/${processId}`);
};

/**
 * Reset a failed turn so it runs again with the same input. The caller
 * enqueues its job, as for a new turn.
 */
export const retryProcessById = async (
  processId: string,
): Promise<IProcess> => {
  const response = await api.post<IProcess>(
    `/v1/generative-process/${processId}/retry`,
  );
  return response.data;
};

/**
 * Stop a turn that is waiting or generating. The stop may end after this
 * returns, so the caller keeps polling the turn until it is cancelled.
 */
export const cancelProcessById = async (
  processId: string,
): Promise<IProcess> => {
  const response = await api.post<IProcess>(
    `/v1/generative-process/${processId}/cancel`,
  );
  return response.data;
};

export const postProcess = async (
  sessionId: number,
  input: Array<File | string>,
): Promise<IProcess> => {
  const formData = new FormData();
  formData.append("session_id", sessionId.toString());

  input.forEach((item, index) => {
    if (item instanceof File) {
      formData.append(`file_${index}`, item);
    } else if (typeof item === "string") {
      formData.append(`text_${index}`, item);
    } else {
      console.error("Unsupported input type:", typeof item);
    }
  });

  const response = await api.post<IProcess>(
    `/v1/generative-process/`,
    formData,
  );
  return response.data;
};
