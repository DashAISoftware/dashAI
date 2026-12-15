import type { SxProps, Theme } from "@mui/material";
import { keyframes } from "@mui/material/styles";
import LogoLine from "./LogoLine";

const pulse = keyframes`
  0%, 100% { opacity: 1; }
  50% { opacity: 0.35; }
`;

interface StatusLineProps {
  color: string;
  pulse?: boolean;
  sx?: SxProps<Theme>;
}

export default function StatusLine({
  color,
  pulse: pulsing = false,
  sx,
}: StatusLineProps) {
  return (
    <LogoLine
      width={14}
      color={color}
      sx={[
        pulsing && {
          animation: `${pulse} 1.4s ease-in-out infinite`,
          "@media (prefers-reduced-motion: reduce)": { animation: "none" },
        },
        ...(Array.isArray(sx) ? sx : [sx]),
      ]}
    />
  );
}
