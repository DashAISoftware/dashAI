import type { ReactNode } from "react";
import { Box } from "@mui/material";
import type { SxProps, Theme } from "@mui/material/styles";
import { CARD_GRID_SX } from "../../styles/cardGrid";

interface CardGridProps {
  children: ReactNode;
  busy?: boolean;
  sx?: SxProps<Theme>;
}

export default function CardGrid({ children, busy, sx = [] }: CardGridProps) {
  return (
    <Box
      sx={[
        { containerType: "inline-size" },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    >
      <Box aria-busy={busy} sx={CARD_GRID_SX}>
        {children}
      </Box>
    </Box>
  );
}
