export type ItemId = string | number;

export interface DataFolder {
  id: number;
  name: string;
}

export interface DataDataset {
  id: number;
  name: string;
  status: number;
  task?: string | null;
  description?: string | null;
  total_rows?: number | null;
  total_columns?: number | null;
  folder_id?: number | null;
  file_path?: string;
  created?: string;
  last_modified?: string;
}

export interface DataDocument {
  id: number;
  name: string;
  status: number;
  folder_id?: number | null;
  content_counts?: Record<string, number>;
  sessions?: { name: string }[];
}

export interface DataNotebook {
  id: number;
  name: string;
  description?: string;
  dataset_id?: number | null;
  document_id?: number | null;
  data_kind?: string;
}

export interface DataDownload {
  id: number;
  name: string;
  source_name?: string;
  status?: string;
}

export interface DataModuleContext {
  datasets: DataDataset[];
  notebooks: DataNotebook[];
  documents: DataDocument[];
  downloads: DataDownload[];
  folders: DataFolder[];
  selectedDatasetId: number | null;
  selectedNotebookId: number | null;
  selectedDocumentId: number | null;
  openFolderIds: Record<number, boolean>;
  setOpenFolderIds: (
    updater: (prev: Record<number, boolean>) => Record<number, boolean>,
  ) => void;
  deleteDatasetById: (id: number) => Promise<boolean>;
  deleteDatasetsByIds: (ids: number[]) => Promise<boolean>;
  removeNotebooksByDatasetId: (id: number) => void;
  editDataset: (id: number, name: string) => Promise<unknown>;
  moveDatasetToFolder: (
    id: number,
    folderId: number | null,
  ) => Promise<unknown>;
  editNotebook: (id: number, name: string) => Promise<unknown>;
  deleteNotebookById: (id: number) => Promise<boolean>;
  deleteNotebooksByIds: (ids: number[]) => Promise<boolean>;
  deleteDownloadById: (id: number) => Promise<boolean>;
  createFolder: (name: string) => Promise<unknown>;
  renameFolder: (id: number, name: string) => Promise<unknown>;
  deleteFolderById: (id: number) => void;
  deleteDocumentById: (id: number) => Promise<boolean>;
  editDocument: (id: number, name: string) => Promise<unknown>;
  moveDocumentToFolder: (
    id: number,
    folderId: number | null,
  ) => Promise<unknown>;
}

export const TASK_KEYS: Record<string, string> = {
  "Tabular Classification": "tabularClassification",
  "Image Classification": "imageClassification",
  "Text Classification": "textClassification",
  Translation: "translation",
  Regression: "regression",
  Forecasting: "forecasting",
  EDA: "eda",
};
