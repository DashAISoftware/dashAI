import { useTheme } from "@mui/material/styles";
import { TagChip } from "../../shared/TagChip";

export interface DocumentStatus {
  label: string;
  palette?: "success" | "error" | "info" | "cancelled";
}

interface DocumentStatusTagProps {
  status: DocumentStatus | null;
}

export default function DocumentStatusTag({ status }: DocumentStatusTagProps) {
  const theme = useTheme();
  if (!status) return null;
  const tone = status.palette ? theme.palette[status.palette].main : undefined;
  return <TagChip label={status.label} tone={tone} />;
}
