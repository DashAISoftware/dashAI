import { Box } from "@mui/material";
import { alpha, keyframes } from "@mui/material/styles";

const pulseKeyframes = keyframes`
  0%, 100% { opacity: 1; }
  50% { opacity: 0.35; }
`;

interface StatusDotProps {
  color: string;
  pulse?: boolean;
  size?: number;
}

export default function StatusDot({
  color,
  pulse = false,
  size = 7,
}: StatusDotProps) {
  return (
    <Box
      component="span"
      aria-hidden
      sx={{
        width: size,
        height: size,
        flexShrink: 0,
        borderRadius: "50%",
        bgcolor: color,
        boxShadow: `0 0 0 3px ${alpha(color, 0.18)}`,
        ...(pulse && {
          animation: `${pulseKeyframes} 1.4s ease-in-out infinite`,
          "@media (prefers-reduced-motion: reduce)": { animation: "none" },
        }),
      }}
    />
  );
}
