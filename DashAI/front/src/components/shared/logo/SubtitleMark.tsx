import type { SxProps, Theme } from "@mui/material";
import LogoLine from "./LogoLine";

interface SubtitleMarkProps {
  color?: string;
  inline?: boolean;
  sx?: SxProps<Theme>;
}

export default function SubtitleMark({
  color,
  inline = false,
  sx,
}: SubtitleMarkProps) {
  return (
    <LogoLine
      width={14}
      color={color}
      inline={inline}
      sx={[inline ? { mr: 2 } : {}, ...(Array.isArray(sx) ? sx : [sx])]}
    />
  );
}
