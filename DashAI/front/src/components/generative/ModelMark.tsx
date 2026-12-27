import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import LogoLine from "../shared/logo/LogoLine";

export const MODEL_MARK_SLOT = 26;

export default function ModelMark() {
  const theme = useTheme();
  return (
    <Box
      aria-hidden
      sx={{
        width: MODEL_MARK_SLOT,
        height: MODEL_MARK_SLOT,
        flexShrink: 0,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        borderRadius: `${theme.layout.radius.control}px`,
        border: `1px solid ${theme.palette.ui.borderMed}`,
        bgcolor: "background.box",
      }}
    >
      <LogoLine width={12} color={theme.palette.accent.teal} />
    </Box>
  );
}
