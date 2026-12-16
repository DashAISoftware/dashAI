import {
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
  type MouseEvent,
} from "react";
import { Box, ButtonBase, Popover, Typography } from "@mui/material";
import { alpha, useTheme, type Theme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";
import { floatingPanelSx as floatingPanelSxJs } from "../../styles/surfaces";
import SubtitleMark from "../shared/logo/SubtitleMark";

export interface StripParam {
  key: string;
  label: string;
  value: string;
}

interface ParamStripProps {
  params: StripParam[];
}

const floatingPanelSx = floatingPanelSxJs as unknown as (
  theme: Theme,
) => Record<string, unknown>;

export default function ParamStrip({ params }: ParamStripProps) {
  const theme = useTheme();
  const { t } = useTranslation(["generative"]);
  const rowRef = useRef<HTMLDivElement>(null);
  const [hidden, setHidden] = useState(0);
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);

  const measure = useCallback(() => {
    const row = rowRef.current;
    if (!row) return;
    const items = Array.from(row.children) as HTMLElement[];
    if (items.length === 0) {
      setHidden(0);
      return;
    }
    const top = items[0].offsetTop;
    const overflowing = items.filter((item) => item.offsetTop > top).length;
    setHidden(overflowing);
  }, []);

  useLayoutEffect(() => {
    measure();
    const row = rowRef.current;
    if (!row || typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(() => measure());
    observer.observe(row);
    return () => observer.disconnect();
  }, [measure, params]);

  if (params.length === 0) return null;

  const linkSx = {
    flexShrink: 0,
    fontSize: "subtitle2.fontSize",
    fontWeight: 600,
    color: "primary.main",
    borderRadius: `${theme.layout.radius.control}px`,
    px: 1.5,
    height: 26,
    "&:hover": { bgcolor: alpha(theme.palette.primary.main, 0.08) },
    "&.Mui-focusVisible": {
      outline: `2px solid ${theme.palette.primary.main}`,
    },
  };

  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 2,
        px: 4,
        minHeight: 36,
        borderTop: `1px solid ${theme.palette.divider}`,
        borderBottom: `1px solid ${theme.palette.divider}`,
        bgcolor: "background.box",
      }}
    >
      <Box
        ref={rowRef}
        aria-label={t("generative:chat.parameters")}
        sx={{
          flex: 1,
          minWidth: 0,
          height: 22,
          overflow: "hidden",
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          columnGap: 4,
          rowGap: 2,
        }}
      >
        {params.map((param) => (
          <Box
            key={param.key}
            component="span"
            title={`${param.label} ${param.value}`}
            sx={{
              display: "inline-flex",
              alignItems: "baseline",
              gap: 1.25,
              maxWidth: 260,
              height: 22,
              lineHeight: "22px",
              fontSize: "subtitle2.fontSize",
              color: "text.secondary",
              whiteSpace: "nowrap",
            }}
          >
            <Box component="span" sx={{ flexShrink: 0 }}>
              {param.label}
            </Box>
            <Box
              component="span"
              sx={{
                fontFamily: "fontFamilyMono",
                fontWeight: 600,
                color: "text.primary",
                overflow: "hidden",
                textOverflow: "ellipsis",
              }}
            >
              {param.value}
            </Box>
          </Box>
        ))}
      </Box>
      {hidden > 0 && (
        <ButtonBase
          aria-haspopup="dialog"
          aria-expanded={Boolean(anchor)}
          onClick={(event: MouseEvent<HTMLElement>) =>
            setAnchor(event.currentTarget)
          }
          sx={[
            linkSx,
            {
              color: "text.primary",
              border: `1px solid ${theme.palette.ui.borderMed}`,
              bgcolor: "background.paper",
              fontFamily: "fontFamilyMono",
              fontSize: "code.fontSize",
            },
          ]}
        >
          {t("generative:chat.moreParameters", { count: hidden })}
        </ButtonBase>
      )}
      <Popover
        open={Boolean(anchor)}
        anchorEl={anchor}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
        transformOrigin={{ vertical: "top", horizontal: "right" }}
        slotProps={{
          paper: {
            sx: {
              ...floatingPanelSx(theme),
              mt: 1,
              width: 380,
              maxWidth: "calc(100vw - 32px)",
              maxHeight: 440,
              display: "flex",
              flexDirection: "column",
            },
          },
        }}
      >
        <Typography
          variant="sectionLabel"
          component="h3"
          sx={{ px: 4, pt: 3.5, pb: 2, color: "text.secondary" }}
        >
          <SubtitleMark inline />
          {t("generative:chat.allParameters")}
        </Typography>
        <Box
          component="dl"
          sx={{
            m: 0,
            px: 4,
            pb: 3,
            overflowY: "auto",
            display: "grid",
            gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1.3fr)",
            columnGap: 4,
            rowGap: 2,
          }}
        >
          {params.map((param) => (
            <Box key={param.key} sx={{ display: "contents" }}>
              <Box
                component="dt"
                sx={{ fontSize: "subtitle2.fontSize", color: "text.secondary" }}
              >
                {param.label}
              </Box>
              <Box
                component="dd"
                sx={{
                  m: 0,
                  fontSize: "subtitle2.fontSize",
                  fontFamily: "fontFamilyMono",
                  fontWeight: 600,
                  overflowWrap: "anywhere",
                }}
              >
                {param.value}
              </Box>
            </Box>
          ))}
        </Box>
      </Popover>
    </Box>
  );
}
