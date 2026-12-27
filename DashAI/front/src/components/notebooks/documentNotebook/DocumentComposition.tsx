import type { ComponentType } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import {
  kindColor,
  kindLabel,
  orderedKinds,
} from "../../documents/documentTypes";
import {
  CONTENT_TYPE_ICONS as TYPE_ICONS_JS,
  contentTypeLabel as contentTypeLabelJs,
} from "./documentItems";

interface TypeInfo {
  count?: number;
  kinds?: Record<string, number>;
}

interface DocumentCompositionProps {
  columnTypes?: Record<string, TypeInfo> | null;
}

const TYPE_ICONS = TYPE_ICONS_JS as unknown as Record<
  string,
  ComponentType<SvgIconProps>
>;
const contentTypeLabel = contentTypeLabelJs as unknown as (
  t: TFunction,
  type: string,
) => string;

export default function DocumentComposition({
  columnTypes,
}: DocumentCompositionProps) {
  const { t } = useTranslation(["datasets"]);
  const theme = useTheme();
  const types = Object.entries(columnTypes ?? {});

  if (types.length === 0) {
    return (
      <Typography variant="subtitle2" sx={{ color: "text.secondary" }}>
        {t("datasets:documentNotebook.noItems")}
      </Typography>
    );
  }

  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
      {types.map(([typeName, info]) => {
        const Icon = TYPE_ICONS[typeName];
        const kinds = info.kinds ?? {};
        const max = Math.max(...Object.values(kinds), 1);
        return (
          <Box key={typeName}>
            <Box
              sx={{ display: "flex", alignItems: "center", gap: 1.5, mb: 1 }}
            >
              {Icon && <Icon sx={{ fontSize: 17, color: "text.secondary" }} />}
              <Typography variant="subtitle1" sx={{ fontWeight: 700, flex: 1 }}>
                {contentTypeLabel(t, typeName)}
              </Typography>
              <Typography
                variant="subtitle2"
                sx={{
                  fontFamily: "fontFamilyMono",
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {info.count ?? 0}
              </Typography>
            </Box>
            {orderedKinds(kinds).map((kind) => (
              <Box
                key={kind}
                sx={{
                  display: "grid",
                  gridTemplateColumns: "minmax(0, 1fr) 96px 36px",
                  alignItems: "center",
                  gap: 2,
                  py: 0.75,
                }}
              >
                <Box
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    gap: 1.5,
                    minWidth: 0,
                  }}
                >
                  <Box
                    sx={{
                      width: 8,
                      height: 8,
                      borderRadius: "50%",
                      flexShrink: 0,
                      bgcolor: kindColor(theme, kind),
                    }}
                  />
                  <Typography variant="subtitle2" noWrap>
                    {kindLabel(t, kind)}
                  </Typography>
                </Box>
                <Box
                  sx={{
                    height: 6,
                    borderRadius: 3,
                    bgcolor: theme.palette.ui.borderLight,
                    overflow: "hidden",
                  }}
                >
                  <Box
                    sx={{
                      height: "100%",
                      width: `${(kinds[kind] / max) * 100}%`,
                      borderRadius: 3,
                      bgcolor: kindColor(theme, kind),
                    }}
                  />
                </Box>
                <Typography
                  variant="subtitle2"
                  sx={{
                    textAlign: "right",
                    fontFamily: "fontFamilyMono",
                    fontVariantNumeric: "tabular-nums",
                  }}
                >
                  {kinds[kind]}
                </Typography>
              </Box>
            ))}
          </Box>
        );
      })}
    </Box>
  );
}
