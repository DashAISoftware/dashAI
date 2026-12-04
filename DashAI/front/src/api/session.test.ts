jest.mock("./api");

import api from "./api";
import { createGenerativeSession } from "./generativeTask";
import { setCurrentProjectId } from "./projects";
import { createRAGSession } from "./rag";
import { getSessions } from "./session";

const SESSION = {
  name: "chat",
  description: "",
  task_name: "TextToTextGenerationTask",
  model_name: "SomeModel",
  display_name: "",
  parameters: {},
};

describe("generative sessions in the current project", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (api.get as jest.Mock).mockResolvedValue({ status: 200, data: [] });
    (api.post as jest.Mock).mockResolvedValue({ status: 201, data: {} });
    setCurrentProjectId(3);
  });

  afterAll(() => setCurrentProjectId(null));

  it("lists the sessions of the current project", async () => {
    await getSessions({ taskName: "RAGTask" });

    expect(api.get).toHaveBeenCalledWith("/v1/generative-session", {
      params: { project_id: 3, task_name: "RAGTask" },
    });
  });

  it("lists none outside a project, without asking the backend", async () => {
    setCurrentProjectId(null);

    await expect(getSessions()).resolves.toEqual([]);
    expect(api.get).not.toHaveBeenCalled();
  });

  it("creates sessions in the current project", async () => {
    await createGenerativeSession(SESSION);
    await createRAGSession(SESSION);

    for (const call of (api.post as jest.Mock).mock.calls) {
      expect(call[0]).toBe("/v1/generative-session/");
      expect(call[2]).toEqual({ params: { project_id: 3 } });
    }
    expect(api.post).toHaveBeenCalledTimes(2);
  });

  it("does not create sessions outside a project", async () => {
    setCurrentProjectId(null);

    await expect(createGenerativeSession(SESSION)).rejects.toThrow(
      "Selecciona un proyecto",
    );
    await expect(createRAGSession(SESSION)).rejects.toThrow(
      "Selecciona un proyecto",
    );
    expect(api.post).not.toHaveBeenCalled();
  });
});
