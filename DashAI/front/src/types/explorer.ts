/** A column set apart from the scope, as SET COLUMN stores it. */
export interface IExplorerTarget {
  idx: number;
  columnName: string;
  valueType?: string;
  dataType?: string;
}

export interface IExplorer {
  id: string;
  exploration_id: number;
  created: Date;
  last_modified: Date;
  columns: object;
  exploration_type: string;
  parameters: object;
  target: IExplorerTarget | null;
  exploration_path: string | null;
  name: string;
  delivery_time: Date | null;
  start_time: Date | null;
  end_time: Date | null;
  status: ExplorerStatus;
}

export enum ExplorerStatus {
  NOT_STARTED,
  DELIVERED,
  STARTED,
  FINISHED,
  ERROR,
}
