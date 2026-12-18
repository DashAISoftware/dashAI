import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { DescriptionBlock } from "../../shared/FormSchemaFieldCard";

interface SplitsCardProps {
  label?: ReactNode;
  description?: string;
  errorMessage?: string;
  children?: ReactNode;
  warning?: boolean;
}

function SplitsCard({
  label,
  description,
  errorMessage,
  children,
  warning,
}: SplitsCardProps) {
  const theme = useTheme();
  const tone = errorMessage
    ? theme.palette.error.main
    : warning
      ? theme.palette.warning.main
      : null;
  return (
    <Box
      sx={{
        bgcolor: "background.paper",
        border: `1px solid ${
          tone ? alpha(tone, 0.6) : theme.palette.ui.borderMed
        }`,
        borderRadius: `${theme.layout.radius.sheet - 2}px`,
        px: 3.5,
        pt: 3,
        pb: 3,
      }}
    >
      {label && (
        <Typography
          variant="subtitle2"
          sx={{
            fontWeight: 600,
            lineHeight: 1.4,
            mb: 2,
            color: tone ?? "text.primary",
          }}
        >
          {label}
        </Typography>
      )}
      <Box
        sx={{
          "& .MuiOutlinedInput-root": {
            borderRadius: `${theme.layout.radius.control}px`,
          },
          "& .MuiInputBase-root": { fontSize: "subtitle2.fontSize" },
        }}
      >
        {children}
      </Box>
      {(description || errorMessage) && (
        <DescriptionBlock
          text={errorMessage ?? description}
          isError={Boolean(errorMessage)}
        />
      )}
    </Box>
  );
}

export default SplitsCard;
