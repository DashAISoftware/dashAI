import { useId, useState } from "react";
import { Box, ButtonBase, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";

interface ReasoningToggleProps {
  text: string;
  label: string;
}

export default function ReasoningToggle({ text, label }: ReasoningToggleProps) {
  const theme = useTheme();
  const [open, setOpen] = useState(false);
  const bodyId = useId();

  return (
    <Box
      sx={{
        mb: 2.5,
        px: 2.5,
        py: 1,
        border: `1px solid ${theme.palette.divider}`,
        borderRadius: `${theme.layout.radius.control}px`,
      }}
    >
      <ButtonBase
        aria-expanded={open}
        aria-controls={open ? bodyId : undefined}
        onClick={() => setOpen((value) => !value)}
        sx={{
          display: "inline-flex",
          alignItems: "center",
          gap: 1.5,
          color: "text.secondary",
          fontSize: "subtitle2.fontSize",
          fontWeight: 500,
          borderRadius: `${theme.layout.radius.control - 2}px`,
          "&:hover": { color: "text.primary" },
          "&.Mui-focusVisible": {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 2,
          },
        }}
      >
        {label}
        <ExpandMoreRoundedIcon
          sx={{
            fontSize: 18,
            transform: open ? "rotate(180deg)" : "none",
            transition: `transform ${theme.layout.motion.fast} ${theme.layout.motion.easing}`,
          }}
        />
      </ButtonBase>
      {open && (
        <Typography
          id={bodyId}
          variant="body2"
          color="text.secondary"
          sx={{ mt: 1.5, whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
        >
          {text}
        </Typography>
      )}
    </Box>
  );
}
