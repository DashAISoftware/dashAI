import { memo, useState, type MouseEvent } from "react";
import { Box, ButtonBase, Menu, MenuItem, Tooltip } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import { useTranslation } from "react-i18next";

const ENCODER_OPTIONS = ["one_hot", "label"];

interface EncoderChipBaseProps {
  encoder?: string | null;
  onSelect: (encoder: string) => void;
  disabled?: boolean;
  encoderLabel?: (encoder?: string | null) => string;
}

const EncoderChipBase = memo(function EncoderChipBase({
  encoder,
  onSelect,
  disabled = false,
  encoderLabel,
}: EncoderChipBaseProps) {
  const theme = useTheme();
  const { t } = useTranslation(["common"]);
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const labelOf = (value?: string | null) =>
    encoderLabel ? encoderLabel(value) : (value ?? t("common:none"));
  const tone = theme.palette.text.secondary;

  return (
    <>
      <Tooltip title={t("common:changeEncoder")} arrow>
        <Box component="span" sx={{ display: "inline-flex" }}>
          <ButtonBase
            disabled={disabled}
            aria-label={`${t("common:encoder")}: ${labelOf(encoder)}`}
            aria-haspopup="menu"
            aria-expanded={anchor ? true : undefined}
            onClick={(event: MouseEvent<HTMLButtonElement>) => {
              event.stopPropagation();
              setAnchor(event.currentTarget);
            }}
            sx={{
              display: "inline-flex",
              alignItems: "center",
              gap: 0.5,
              height: 20,
              pl: 2,
              pr: 1,
              borderRadius: `${theme.layout.radius.pill}px`,
              fontSize: "body2.fontSize",
              fontWeight: 600,
              color: tone,
              bgcolor: alpha(tone, 0.1),
              border: `1px solid ${alpha(tone, 0.18)}`,
              "&:hover": { bgcolor: alpha(tone, 0.16) },
              "&.Mui-focusVisible": {
                outline: `2px solid ${theme.palette.primary.main}`,
                outlineOffset: 1,
              },
              "&.Mui-disabled": { opacity: 0.6 },
            }}
          >
            {labelOf(encoder)}
            <ExpandMoreIcon sx={{ fontSize: 14 }} />
          </ButtonBase>
        </Box>
      </Tooltip>
      {anchor && (
        <Menu
          anchorEl={anchor}
          open={Boolean(anchor)}
          onClose={() => setAnchor(null)}
          slotProps={{ list: { dense: true } }}
        >
          {ENCODER_OPTIONS.map((option) => (
            <MenuItem
              key={option}
              selected={option === encoder}
              onClick={() => {
                setAnchor(null);
                onSelect(option);
              }}
              sx={{ fontSize: "subtitle2.fontSize" }}
            >
              {labelOf(option)}
            </MenuItem>
          ))}
        </Menu>
      )}
    </>
  );
});

export default EncoderChipBase;
