import { Fragment, type ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";

export default function FactLine({ items }: { items: ReactNode[] }) {
  const theme = useTheme();
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        flexWrap: "wrap",
        columnGap: 2,
        rowGap: 0.5,
      }}
    >
      {items.map((item, index) => (
        <Fragment key={index}>
          {index > 0 && (
            <Box
              aria-hidden
              sx={{ width: "1px", height: 12, bgcolor: theme.palette.divider }}
            />
          )}
          <Typography
            variant="subtitle2"
            component="div"
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 1.25,
              color: "text.secondary",
            }}
          >
            {item}
          </Typography>
        </Fragment>
      ))}
    </Box>
  );
}
