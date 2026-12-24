import { Box } from "@mui/material";
import { useTranslation } from "react-i18next";

import ArtifactViewerView from "../shared/ArtifactViewer";
import {
  artifactTitleNode,
  featureClassText,
} from "../shared/FeatureClassLabel";
import type { ComponentType, ReactNode } from "react";

const FALLBACK_LANG = "en";

const ArtifactViewer = ArtifactViewerView as unknown as ComponentType<{
  artifact: { type: string; title: string; payload: string };
  expandTitle: ReactNode;
}>;

interface StoryBoxProps {
  story?: Record<string, string> | null;
  groupTitle?: string | null;
}

export default function StoryBox({ story, groupTitle = null }: StoryBoxProps) {
  const { t, i18n } = useTranslation(["explainers"]);

  if (!story) return null;

  const lang = i18n.language?.split("-")[0];
  const text = story[lang] ?? story[FALLBACK_LANG];
  if (!text) return null;

  const storyTitle = t("explainers:label.storyTitle");
  const label = groupTitle
    ? `${storyTitle} ${featureClassText(groupTitle) ?? groupTitle}`
    : storyTitle;
  const heading = groupTitle ? (
    <Box
      component="span"
      sx={{ display: "inline-flex", alignItems: "center", gap: 3 }}
    >
      <span>{storyTitle}</span>
      {artifactTitleNode(groupTitle)}
    </Box>
  ) : (
    storyTitle
  );

  return (
    <ArtifactViewer
      artifact={{ type: "text", title: label, payload: text }}
      expandTitle={heading}
    />
  );
}
