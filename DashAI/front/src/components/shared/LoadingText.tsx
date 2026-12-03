import type { ElementType, ReactNode } from "react";
import { Box, type SxProps, type Theme } from "@mui/material";
import { keyframes } from "@mui/material/styles";

const sweep = keyframes`
  0% { -webkit-mask-position: 100% 0; mask-position: 100% 0; }
  100% { -webkit-mask-position: 0% 0; mask-position: 0% 0; }
`;

const MASK =
  "linear-gradient(100deg, rgba(0,0,0,0.4) 0%, rgba(0,0,0,0.4) 35%, #000 50%, rgba(0,0,0,0.4) 65%, rgba(0,0,0,0.4) 100%)";

interface LoadingTextProps {
  children: ReactNode;
  component?: ElementType;
  tone?: string;
  live?: boolean;
  sx?: SxProps<Theme>;
}

export default function LoadingText({
  children,
  component = "span",
  tone,
  live = false,
  sx,
}: LoadingTextProps) {
  return (
    <Box
      component={component}
      role={live ? "status" : undefined}
      aria-live={live ? "polite" : undefined}
      sx={[
        {
          display: "inline-block",
          color: tone ?? "inherit",
          WebkitMaskImage: MASK,
          maskImage: MASK,
          WebkitMaskSize: "300% 100%",
          maskSize: "300% 100%",
          WebkitMaskRepeat: "repeat",
          maskRepeat: "repeat",
          animation: `${sweep} 1.6s ease-in-out infinite`,
          "@media (prefers-reduced-motion: reduce)": {
            animation: "none",
            WebkitMaskImage: "none",
            maskImage: "none",
          },
        },
        ...(Array.isArray(sx) ? sx : sx ? [sx] : []),
      ]}
    >
      {children}
    </Box>
  );
}
