/** Whether a run can predict, as the runs API decides it. */
export interface IRunPrediction {
  available: boolean;
  /** A code for why not; null when the run can predict. */
  reason: string | null;
  /** The reason in words, shown as the backend sends it. */
  detail: string | null;
  /** The column a prediction of the run is written to. */
  column: string | null;
}

export interface IRun {
  id: string;
  model_session_id: string;
  evaluation_strategy: string;
  created: Date;
  last_modified: Date;
  model_name: string;
  parameters: object;
  optimizer_name: string;
  optimizer_parameters: object;
  goal_metric: string;
  plot_path: string;
  train_metrics: object;
  test_metrics: object;
  validation_metrics: object;
  full_metrics: object;
  artifacts: object;
  run_name: string;
  run_description: string;
  status: string;
  start_time: Date;
  end_time: Date;
  nested?: object;
  prediction?: IRunPrediction;
}
