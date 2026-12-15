import type { ReactNode } from "react";
import { Box, Divider, Stack, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useTranslation } from "react-i18next";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";
import TagChipList from "../shared/TagChip";
import {
  DescriptionText,
  type DetailsSection,
  type PickableComponent,
} from "./componentTypes";
import SubtitleMark from "../shared/logo/SubtitleMark";

interface ComponentDetailsPanelProps {
  component?: PickableComponent | null;
  getIcon?: (component: PickableComponent) => ReactNode;
  extraSections?: DetailsSection[];
  categoryKey?: string;
  dataTour?: string;
}

const descriptionOf = (component: PickableComponent) =>
  component.description ?? component.schema?.description ?? "";

export default function ComponentDetailsPanel({
  component,
  getIcon,
  extraSections,
  categoryKey = "type",
  dataTour,
}: ComponentDetailsPanelProps) {
  const theme = useTheme();
  const { t } = useTranslation("custom");
  const tags = component
    ? component.schema?.tags || component.metadata?.tags || []
    : [];
  const category = component ? component[categoryKey] : null;
  const icon = component ? getIcon?.(component) : null;

  const label = (text: string) => (
    <Typography variant="sectionLabel" component="div" color="text.secondary">
      <SubtitleMark inline />
      {text}
    </Typography>
  );

  return (
    <SideBar data-tour={dataTour}>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <RightBarHeader title={t("componentDetails")} Icon={InfoOutlinedIcon} />
        {!component || !component.name ? (
          <Box
            sx={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              p: 6,
            }}
          >
            <Typography
              variant="body2"
              color="text.secondary"
              textAlign="center"
            >
              {t("selectAnItemToShowInfo")}
            </Typography>
          </Box>
        ) : (
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
            <Stack spacing={4} sx={{ p: 4.5 }}>
              <Stack direction="row" spacing={3} alignItems="center">
                {icon && (
                  <Box
                    sx={{
                      width: 40,
                      height: 40,
                      borderRadius: `${theme.layout.radius.surface}px`,
                      bgcolor: "primary.main",
                      color: "primary.contrastText",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      flexShrink: 0,
                    }}
                  >
                    {icon}
                  </Box>
                )}
                <Box sx={{ minWidth: 0 }}>
                  <Typography noWrap sx={{ fontSize: 16, fontWeight: 700 }}>
                    {component.display_name || component.name}
                  </Typography>
                  {typeof category === "string" && category && (
                    <Typography
                      sx={{ fontSize: 12.5, color: "text.secondary" }}
                    >
                      {category}
                    </Typography>
                  )}
                </Box>
              </Stack>
              <Box>
                {label(t("description"))}
                <Typography
                  component="div"
                  sx={{
                    mt: 1.5,
                    fontSize: 13.5,
                    lineHeight: 1.6,
                    "& a": { overflowWrap: "anywhere" },
                  }}
                >
                  {descriptionOf(component) ? (
                    <DescriptionText text={descriptionOf(component)} />
                  ) : (
                    t("noDescriptionAvailable")
                  )}
                </Typography>
              </Box>
              {tags.length > 0 && (
                <Box>
                  {label(t("tags"))}
                  <TagChipList tags={tags} sx={{ mt: 1.5 }} />
                </Box>
              )}
              {extraSections?.map((section) => (
                <Box key={section.title}>
                  <Divider sx={{ mb: 4 }} />
                  {label(section.title)}
                  <Box sx={{ mt: 1.5 }}>{section.content}</Box>
                </Box>
              ))}
            </Stack>
          </Box>
        )}
      </Box>
    </SideBar>
  );
}
