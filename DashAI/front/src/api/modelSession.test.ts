jest.mock("./api");

import api from "./api";
import { createModelSession } from "./modelSession";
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
