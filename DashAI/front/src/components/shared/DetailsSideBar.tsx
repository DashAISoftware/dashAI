import type { ReactNode } from "react";
import { Box, Typography } from "@mui/material";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import SideBar from "../threeSectionLayout/panelContainers/SideBar";
import RightBarHeader from "../threeSectionLayout/panelContainers/RightBarHeader";

interface DetailsSideBarProps {
  title: string;
  emptyText: string;
  empty: boolean;
  dataTour?: string;
  children?: ReactNode;
}

export function DetailsTitle({
  title,
  adornment,
  summary,
  actions,
}: {
  title: string;
  adornment?: ReactNode;
  summary?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <Box>
      <Box sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}>
        <Typography
          variant="h5"
          component="h3"
          sx={{ overflowWrap: "anywhere" }}
        >
          {title}
        </Typography>
        {adornment}
      </Box>
      {summary && (
        <Typography variant="subtitle2" sx={{ mt: 1, color: "text.secondary" }}>
          {summary}
        </Typography>
      )}
      {actions}
    </Box>
  );
}

export default function DetailsSideBar({
  title,
  emptyText,
  empty,
  dataTour,
  children,
}: DetailsSideBarProps) {
  return (
    <SideBar data-tour={dataTour}>
      <Box
        sx={{
          display: "flex",
          flexDirection: "column",
          height: "100%",
          minHeight: 0,
        }}
      >
        <RightBarHeader title={title} Icon={InfoOutlinedIcon} />
        {empty ? (
          <Box
            sx={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              p: 6,
            }}
          >
            <Typography
              variant="subtitle2"
              sx={{ color: "text.secondary", textAlign: "center" }}
            >
              {emptyText}
            </Typography>
          </Box>
        ) : (
          <Box sx={{ flex: 1, minHeight: 0, overflowY: "auto", px: 3, py: 4 }}>
            <Box sx={{ display: "flex", flexDirection: "column", gap: 5 }}>
              {children}
            </Box>
          </Box>
        )}
      </Box>
    </SideBar>
  );
}
