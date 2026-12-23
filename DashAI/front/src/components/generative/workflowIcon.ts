import type { ComponentType } from "react";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import { WORKFLOW_ENTRY_POINTS as WORKFLOW_ENTRY_POINTS_JS } from "./workflowEntryPoints";
import { INFERENCE_WORKFLOW_NAME } from "../../constants/generativeWorkflows";

const WORKFLOW_ENTRY_POINTS = WORKFLOW_ENTRY_POINTS_JS as unknown as Record<
  string,
  { Icon: ComponentType<SvgIconProps> }
>;

export default function workflowIcon(
  name?: string | null,
): ComponentType<SvgIconProps> {
  return (
    WORKFLOW_ENTRY_POINTS[name ?? ""] ??
    WORKFLOW_ENTRY_POINTS[INFERENCE_WORKFLOW_NAME]
  ).Icon;
}
