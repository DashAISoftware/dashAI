import React from "react";
import Box from "@mui/material/Box";
import ToggleButton from "@mui/material/ToggleButton";
import ToggleButtonGroup from "@mui/material/ToggleButtonGroup";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import ContentHeader from "../mem-utils/ContentHeader";
import DataTable from "../mem-utils/DataTable";
import StatusChip from "../mem-utils/StatusChip";
import {
  STATUS_LABELS,
  formatDate,
  requestTitle,
} from "../mem-utils/requestUtils";

export default function ManageRequestsContent({
  requests,
  pendingOnly,
  onChangePendingOnly,
  selectedRequestId,
  onSelectRequest,
}) {
  const theme = useTheme();
  const pendingCount = requests.filter(
    (request) => request.status === "pending",
  ).length;
  const rows = pendingOnly
    ? requests.filter((request) => request.status === "pending")
    : requests;

  const columns = [
    {
      key: "title",
      label: "Solicitud",
      width: "2fr",
      render: (request, selected) => (
        <Box sx={{ minWidth: 0 }}>
          <Typography
            variant="body2"
            sx={{
              color: theme.palette.text.primary,
              fontWeight: selected ? 500 : 400,
            }}
          >
            {requestTitle(request)}
          </Typography>
          <Typography
            variant="caption"
            sx={{ color: theme.palette.text.disabled }}
          >
            {formatDate(request.created)}
          </Typography>
        </Box>
      ),
    },
    {
      key: "requester",
      label: "Solicitante",
      render: (request) => (
        <Typography
          variant="body2"
          sx={{ color: theme.palette.text.secondary }}
        >
          {request.requester.social_name}
        </Typography>
      ),
    },
    {
      key: "project",
      label: "Proyecto",
      render: (request) => (
        <Typography
          variant="body2"
          sx={{ color: theme.palette.text.secondary }}
        >
          {request.project.name}
        </Typography>
      ),
    },
    {
      key: "status",
      label: "Estado",
      render: (request) => (
        <StatusChip status={STATUS_LABELS[request.status]} />
      ),
    },
  ];

  return (
    <>
      <ContentHeader
        title="Solicitudes de acceso"
        subtitle={`${requests.length} solicitudes · ${pendingCount} pendientes`}
        action={
          <ToggleButtonGroup
            size="small"
            exclusive
            value={pendingOnly ? "pending" : "all"}
            onChange={(event, value) => {
              if (value) onChangePendingOnly(value === "pending");
            }}
          >
            <ToggleButton value="pending" sx={{ textTransform: "none" }}>
              Pendientes
            </ToggleButton>
            <ToggleButton value="all" sx={{ textTransform: "none" }}>
              Todas
            </ToggleButton>
          </ToggleButtonGroup>
        }
      />

      {rows.length === 0 ? (
        <Typography variant="body2" sx={{ color: theme.palette.text.disabled }}>
          {pendingOnly
            ? "No hay solicitudes pendientes de revisión."
            : "No hay solicitudes para revisar."}
        </Typography>
      ) : (
        <DataTable
          columns={columns}
          rows={rows}
          selectedId={selectedRequestId}
          onRowClick={(request) => onSelectRequest(request.id)}
          actionLabel="Revisar"
        />
      )}
    </>
  );
}
