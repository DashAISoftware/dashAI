jest.mock("./api");

import api from "./api";
import { createFolder, getFolders } from "./folders";
import { setCurrentProjectId } from "./projects";

describe("folders in the current project", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (api.get as jest.Mock).mockResolvedValue({ data: [] });
    (api.post as jest.Mock).mockResolvedValue({ data: {} });
    setCurrentProjectId(3);
  });

  afterAll(() => setCurrentProjectId(null));

  it("lists the folders of the current project", async () => {
    await getFolders();

    expect(api.get).toHaveBeenCalledWith("/v1/folder/", {
      params: { project_id: 3 },
    });
  });

  it("lists only universal folders outside a project", async () => {
    setCurrentProjectId(null);

    await getFolders();

    expect(api.get).toHaveBeenCalledWith("/v1/folder/", { params: {} });
  });

  it("creates folders in the current project", async () => {
    await createFolder("raw");

    expect(api.post).toHaveBeenCalledWith(
      "/v1/folder/",
      { name: "raw" },
      { params: { project_id: 3 } },
    );
  });

  it("does not create folders outside a project", async () => {
    setCurrentProjectId(null);

    await expect(createFolder("raw")).rejects.toThrow("Selecciona un proyecto");
    expect(api.post).not.toHaveBeenCalled();
  });
});
