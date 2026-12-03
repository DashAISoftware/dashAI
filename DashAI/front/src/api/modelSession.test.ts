jest.mock("./api");

import api from "./api";
import {
  createModelSession,
  getPreprocessingStructure,
  validateColumns,
} from "./modelSession";
import { setCurrentProjectId } from "./projects";

const IN_PROJECT = { params: { project_id: 3 } };

describe("createModelSession", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (api.post as jest.Mock).mockResolvedValue({ data: { id: "session-1" } });
    setCurrentProjectId(3);
  });

  afterAll(() => setCurrentProjectId(null));

  it("includes preprocessing and input_column_refs in the request body", async () => {
    await createModelSession(
      1,
      "TabularClassificationTask",
      "session-1",
      [],
      ["label"],
      [],
      [],
      [],
      "holdout",
      JSON.parse("{}"),
      [
        {
          converter: "Binarizer",
          params: { threshold: 0.5 },
          scope: [{ kind: "raw", name: "age" }],
        },
      ],
      [{ kind: "group", step: 0 }],
    );

    expect(api.post).toHaveBeenCalledWith(
      "/v1/model-session/",
      expect.objectContaining({
        preprocessing: [
          {
            converter: "Binarizer",
            params: { threshold: 0.5 },
            scope: [{ kind: "raw", name: "age" }],
          },
        ],
        input_column_refs: [{ kind: "group", step: 0 }],
      }),
      IN_PROJECT,
    );
  });

  it("defaults preprocessing and input_column_refs to empty arrays", async () => {
    await createModelSession(
      1,
      "TabularClassificationTask",
      "session-2",
      ["age"],
      ["label"],
      [],
      [],
      [],
      "holdout",
      JSON.parse("{}"),
    );

    expect(api.post).toHaveBeenCalledWith(
      "/v1/model-session/",
      expect.objectContaining({ preprocessing: [], input_column_refs: [] }),
      IN_PROJECT,
    );
  });

  it("refuses to create a session outside a project", async () => {
    setCurrentProjectId(null);

    await expect(
      createModelSession(
        1,
        "TabularClassificationTask",
        "session-3",
        ["age"],
        ["label"],
        [],
        [],
        [],
        "holdout",
        JSON.parse("{}"),
      ),
    ).rejects.toThrow("Selecciona un proyecto");
    expect(api.post).not.toHaveBeenCalled();
  });
});

describe("session wizard checks", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (api.post as jest.Mock).mockResolvedValue({ data: {} });
    setCurrentProjectId(3);
  });

  afterAll(() => setCurrentProjectId(null));

  it("validates columns in the current project", async () => {
    await validateColumns("TabularClassificationTask", 1, ["age"], ["label"]);

    expect(api.post).toHaveBeenCalledWith(
      "/v1/model-session/validation",
      expect.objectContaining({ dataset_id: 1 }),
      IN_PROJECT,
    );
  });

  it("estimates the preprocessing structure in the current project", async () => {
    await getPreprocessingStructure({
      datasetId: 1,
      candidates: ["age"],
      outputColumns: ["label"],
      steps: [],
    });

    expect(api.post).toHaveBeenCalledWith(
      "/v1/model-session/preprocessing/structure",
      expect.objectContaining({ dataset_id: 1 }),
      IN_PROJECT,
    );
  });

  it("refuses both outside a project", async () => {
    setCurrentProjectId(null);

    await expect(
      validateColumns("TabularClassificationTask", 1, ["age"], ["label"]),
    ).rejects.toThrow("Selecciona un proyecto");
    await expect(
      getPreprocessingStructure({
        datasetId: 1,
        candidates: ["age"],
        outputColumns: ["label"],
        steps: [],
      }),
    ).rejects.toThrow("Selecciona un proyecto");
    expect(api.post).not.toHaveBeenCalled();
  });
});
