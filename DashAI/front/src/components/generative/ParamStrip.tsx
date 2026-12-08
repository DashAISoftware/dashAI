import {
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
  type MouseEvent,
} from "react";
import { Box, ButtonBase, Popover, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { useTranslation } from "react-i18next";

export interface StripParam {
  key: string;
  label: string;
  value: string;
}

interface ParamStripProps {
  params: StripParam[];
  onEdit?: () => void;
}

const MONO = '"Geist Mono", monospace';

export default function ParamStrip({ params, onEdit }: ParamStripProps) {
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
    fontSize: 12.5,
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
              fontSize: 12.5,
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
                fontFamily: MONO,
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
              fontFamily: MONO,
              fontSize: 12,
            },
          ]}
        >
          {t("generative:chat.moreParameters", { count: hidden })}
        </ButtonBase>
      )}
      {onEdit && (
        <ButtonBase onClick={onEdit} sx={linkSx}>
          {t("generative:chat.editParameters")}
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
              mt: 1,
              width: 380,
              maxWidth: "calc(100vw - 32px)",
              maxHeight: 440,
              display: "flex",
              flexDirection: "column",
              borderRadius: `${theme.layout.radius.surface + 2}px`,
              border: `1px solid ${theme.palette.ui.borderMed}`,
            },
          },
        }}
      >
        <Typography
          variant="sectionLabel"
          component="h3"
          sx={{ px: 4, pt: 3.5, pb: 2, color: "text.secondary" }}
        >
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
                sx={{ fontSize: 12.5, color: "text.secondary" }}
              >
                {param.label}
              </Box>
              <Box
                component="dd"
                sx={{
                  m: 0,
                  fontSize: 12.5,
                  fontFamily: MONO,
                  fontWeight: 600,
                  overflowWrap: "anywhere",
                }}
              >
                {param.value}
              </Box>
            </Box>
          ))}
        </Box>
        {onEdit && (
          <Box
            sx={{
              px: 3,
              py: 2,
              borderTop: `1px solid ${theme.palette.divider}`,
              display: "flex",
              justifyContent: "flex-end",
            }}
          >
            <ButtonBase
              onClick={() => {
                setAnchor(null);
                onEdit();
              }}
              sx={linkSx}
            >
              {t("generative:chat.editParameters")}
            </ButtonBase>
          </Box>
        )}
      </Popover>
    </Box>
  );
}
