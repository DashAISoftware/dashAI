import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";

export default function RightBarEmpty({ children }: { children: ReactNode }) {
  return (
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
        variant="subtitle2"
        sx={{ color: "text.secondary", textAlign: "center" }}
      >
        {children}
      </Typography>
    </Box>
  );
}
