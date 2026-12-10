import { useState, type ComponentType, type MouseEvent } from "react";
import {
  Box,
  IconButton,
  Menu,
  MenuItem,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import type { SvgIconProps } from "@mui/material/SvgIcon";
import AttachFileRoundedIcon from "@mui/icons-material/AttachFileRounded";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { iconTileSx } from "../../../styles/surfaces";
import {
  MEDIA_KINDS as MEDIA_KINDS_JS,
  MEDIA_ORDER as MEDIA_ORDER_JS,
  isActive as isActiveJs,
  parseCardinality as parseCardinalityJs,
} from "./constants";

export type Cardinality =
  number | "n" | { min?: number; max?: number | "n" } | undefined;

export type InputsCardinality = Record<string, Cardinality>;

interface Range {
  min: number;
  max: number;
}

const MEDIA_KINDS = MEDIA_KINDS_JS as unknown as Record<
  string,
  { accept: string; icon: ComponentType<SvgIconProps>; tooltipKey: string }
>;
const MEDIA_ORDER = MEDIA_ORDER_JS as unknown as string[];
const isActive = isActiveJs as unknown as (value: Cardinality) => boolean;
const parseCardinality = parseCardinalityJs as unknown as (
  value: Cardinality,
) => Range;

const MONO = '"Geist Mono", monospace';

export function requirementText({ min, max }: Range, t: TFunction): string {
  if (min === max) return t("generative:attach.exactly", { n: min });
  if (max === Infinity)
    return min > 0
      ? t("generative:attach.atLeast", { min })
      : t("generative:attach.any");
  if (min === 0) return t("generative:attach.upTo", { max });
  return t("generative:attach.between", { min, max });
}

interface AttachMenuProps {
  disabled: boolean;
  inputsCardinality: InputsCardinality;
  filesByKind: Record<string, File[] | undefined>;
  onPick: (kind: string) => void;
}

export default function AttachMenu({
  disabled,
  inputsCardinality,
  filesByKind,
  onPick,
}: AttachMenuProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative"]);
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const supported = MEDIA_ORDER.some((kind) =>
    isActive(inputsCardinality[kind]),
  );
  const label = supported
    ? t("generative:label.attachMedia")
    : t("generative:attach.notSupported");

  return (
    <>
      <Tooltip title={label}>
        <span>
          <IconButton
            aria-label={t("generative:label.attachMedia")}
            aria-haspopup="menu"
            aria-expanded={Boolean(anchor)}
            disabled={disabled || !supported}
            onClick={(event: MouseEvent<HTMLElement>) =>
              setAnchor(event.currentTarget)
            }
            sx={{
              width: 34,
              height: 34,
              borderRadius: `${theme.layout.radius.control}px`,
              border: `1px solid ${theme.palette.ui.borderMed}`,
              color: anchor ? "primary.main" : "text.secondary",
              "& svg": { fontSize: 19 },
              "&:hover": {
                color: "primary.main",
                borderColor: alpha(theme.palette.primary.main, 0.55),
                bgcolor: "transparent",
              },
              "&.Mui-disabled": { opacity: 0.45 },
            }}
          >
            <AttachFileRoundedIcon />
          </IconButton>
        </span>
      </Tooltip>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "top", horizontal: "left" }}
        transformOrigin={{ vertical: "bottom", horizontal: "left" }}
        slotProps={{ paper: { sx: { mt: -1, minWidth: 270 } } }}
      >
        {MEDIA_ORDER.map((kind) => {
          const { icon: Icon, tooltipKey } = MEDIA_KINDS[kind];
          const enabled = isActive(inputsCardinality[kind]);
          const range = parseCardinality(inputsCardinality[kind]);
          const count = (filesByKind[kind] ?? []).length;
          const full = count >= range.max;
          return (
            <MenuItem
              key={kind}
              disabled={!enabled || full}
              onClick={() => {
                setAnchor(null);
                onPick(kind);
              }}
              sx={{ gap: 2.5, py: 1.5, alignItems: "center" }}
            >
              <Box sx={iconTileSx(theme, theme.palette.primary.main, 28)}>
                <Icon sx={{ fontSize: 16 }} />
              </Box>
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography sx={{ fontSize: 13, fontWeight: 600 }}>
                  {t(`generative:${tooltipKey}`)}
                </Typography>
                <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                  {enabled
                    ? requirementText(range, t)
                    : t("generative:attach.notSupported")}
                </Typography>
              </Box>
              {enabled && (
                <Typography
                  component="span"
                  sx={{
                    fontFamily: MONO,
                    fontSize: 12,
                    color: "text.secondary",
                  }}
                >
                  {range.max === Infinity ? count : `${count}/${range.max}`}
                </Typography>
              )}
            </MenuItem>
          );
        })}
      </Menu>
    </>
  );
}
