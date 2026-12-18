import React, { useState } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import api from "../../../api/api";
import { CategoryIcon } from "./CategoryIcon";

export default function ToolImage({
  tool,
  opacity = 1,
  style,
  fallbackSx,
  loading,
  onError,
}) {
  const theme = useTheme();
  const src = `${api.defaults.baseURL}/v1/component/image/${tool.name}/`;
  const [failedSrc, setFailedSrc] = useState(null);

  if (failedSrc === src) {
    return (
      <Box
        sx={{
          width: "100%",
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          opacity,
          ...fallbackSx,
        }}
      >
        <CategoryIcon
          icon={tool.metadata?.icon}
          color={theme.palette.text.secondary}
        />
      </Box>
    );
  }

  return (
    <img
      loading={loading}
      src={src}
      alt={tool.display_name}
      onError={() => {
        setFailedSrc(src);
        onError?.();
      }}
      style={{
        width: "100%",
        height: "100%",
        objectFit: "cover",
        opacity,
        ...style,
      }}
    />
  );
}
