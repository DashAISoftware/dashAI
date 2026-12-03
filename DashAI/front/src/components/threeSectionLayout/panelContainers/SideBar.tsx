import { Box, type BoxProps } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useSheetLayout } from "../../layout/sheetLayout";

export default function SideBar({ children, ...props }: BoxProps) {
  const theme = useTheme();
  const sheets = useSheetLayout();

  return (
    <Box
      width="100%"
      height="100%"
      display="flex"
      flexDirection="column"
      justifyContent="space-between"
      sx={{
        bgcolor: sheets ? "transparent" : "background.box",
        borderBottom: sheets ? "none" : `0.1px solid ${theme.palette.divider}`,
      }}
      {...props}
    >
      {children}
    </Box>
  );
}
