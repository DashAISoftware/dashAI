import { Box, type BoxProps } from "@mui/material";

export default function SideBar({ children, ...props }: BoxProps) {
  return (
    <Box
      width="100%"
      height="100%"
      display="flex"
      flexDirection="column"
      justifyContent="space-between"
      {...props}
    >
      {children}
    </Box>
  );
}
