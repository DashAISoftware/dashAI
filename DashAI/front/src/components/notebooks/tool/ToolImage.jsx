import React, { useState } from "react";
import { Box } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import api from "../../../api/api";
import { CategoryIcon } from "./CategoryIcon";

export default function ToolImage({ tool, opacity = 1 }) {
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
      src={src}
      alt={tool.display_name}
      onError={() => setFailedSrc(src)}
      style={{ width: "100%", height: "100%", objectFit: "cover", opacity }}
    />
  );
}
