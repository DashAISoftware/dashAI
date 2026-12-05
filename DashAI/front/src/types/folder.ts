export interface IFolder {
  id: number;
  // null for universal folders, which only administrators change
  project_id: number | null;
  name: string;
  created: string;
  last_modified: string;
}
