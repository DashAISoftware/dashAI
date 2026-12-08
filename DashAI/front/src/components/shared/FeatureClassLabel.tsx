import type { ReactNode } from "react";
import { Box } from "@mui/material";
import { TagChip } from "./TagChip";

const FEATURE_CLASS_TITLE = /^Feature: (.+) - Class: (.+)$/;

export interface FeatureClassTitle {
  feature: string;
  className: string;
}

export function parseFeatureClassTitle(
  title: unknown,
): FeatureClassTitle | null {
  if (typeof title !== "string") return null;
  const match = FEATURE_CLASS_TITLE.exec(title.trim());
  if (!match) return null;
  return { feature: match[1], className: match[2] };
}

export function featureClassText(title: unknown): string | null {
  const parsed = parseFeatureClassTitle(title);
  return parsed ? `${parsed.feature} ${parsed.className}` : null;
}

export default function FeatureClassLabel({
  feature,
  className,
}: FeatureClassTitle) {
  return (
    <Box
      component="span"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        flexWrap: "wrap",
        gap: 2,
        minWidth: 0,
        maxWidth: "100%",
      }}
    >
      <Box component="span" sx={{ overflowWrap: "anywhere", minWidth: 0 }}>
        {feature}
      </Box>
      <TagChip label={className} />
    </Box>
  );
}

export function artifactTitleNode(title: ReactNode): ReactNode {
  const parsed = parseFeatureClassTitle(title);
  return parsed ? <FeatureClassLabel {...parsed} /> : title;
}
