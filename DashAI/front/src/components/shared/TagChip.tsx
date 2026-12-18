import type { MouseEvent } from "react";
import { Box, ButtonBase, type SxProps, type Theme } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";

interface TagChipProps {
  label: string;
  onClick?: (event: MouseEvent<HTMLButtonElement>) => void;
  selected?: boolean;
  tone?: string;
  marker?: string;
}

export function TagChip({
  label,
  onClick,
  selected = false,
  tone,
  marker,
}: TagChipProps) {
  const theme = useTheme();
  const accent = marker ?? tone ?? theme.palette.primary.main;
  const highlighted = selected || Boolean(tone) || Boolean(marker);
  const sx: SxProps<Theme> = {
    display: "inline-flex",
    alignItems: "center",
    gap: 1.25,
    maxWidth: "100%",
    height: 22,
    pl: 1.75,
    pr: 2.25,
    borderRadius: "6px",
    border: `1px solid ${
      highlighted
        ? alpha(accent, marker ? 0.35 : 0.5)
        : theme.palette.ui.borderMed
    }`,
    bgcolor: highlighted
      ? alpha(accent, marker ? 0.1 : 0.08)
      : "background.box",
    color: marker ? "text.primary" : highlighted ? accent : "text.secondary",
    fontFamily: "fontFamilyMono",
    fontSize: "code.fontSize",
    fontWeight: 500,
    lineHeight: 1,
    whiteSpace: "nowrap",
  };
  const content = (
    <>
      <Box
        component="span"
        aria-hidden
        sx={{
          width: 7,
          height: 2,
          flexShrink: 0,
          borderRadius: "1px",
          bgcolor: highlighted ? accent : alpha(accent, 0.55),
          transform: `skewY(${theme.layout.dash.slope})`,
        }}
      />
      <Box
        component="span"
        sx={{ overflow: "hidden", textOverflow: "ellipsis", minWidth: 0 }}
      >
        {label}
      </Box>
    </>
  );
  if (onClick) {
    return (
      <ButtonBase
        onClick={onClick}
        aria-pressed={selected}
        sx={[
          sx,
          {
            "&:hover": {
              borderColor: alpha(accent, 0.5),
              color: "text.primary",
            },
            "&.Mui-focusVisible": {
              outline: `2px solid ${accent}`,
              outlineOffset: 1,
            },
          },
        ]}
      >
        {content}
      </ButtonBase>
    );
  }
  return (
    <Box component="span" sx={sx}>
      {content}
    </Box>
  );
}

interface TagChipListProps {
  tags: string[];
  onTagClick?: (tag: string) => void;
  selected?: string[];
  sx?: SxProps<Theme>;
}

export default function TagChipList({
  tags,
  onTagClick,
  selected = [],
  sx,
}: TagChipListProps) {
  if (!tags || tags.length === 0) return null;
  return (
    <Box
      component="ul"
      sx={[
        {
          listStyle: "none",
          m: 0,
          p: 0,
          display: "flex",
          flexWrap: "wrap",
          gap: 1,
          minWidth: 0,
        },
        ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
      ]}
    >
      {tags.map((tag) => (
        <Box
          component="li"
          key={tag}
          sx={{ display: "flex", minWidth: 0, maxWidth: "100%" }}
        >
          <TagChip
            label={tag}
            selected={selected.includes(tag)}
            onClick={onTagClick ? () => onTagClick(tag) : undefined}
          />
        </Box>
      ))}
    </Box>
  );
}
