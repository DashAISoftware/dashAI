import React from "react";
import { useNavigate } from "react-router-dom";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";
import TravelExploreIcon from "@mui/icons-material/TravelExplore";

import ActionButton from "../mem-utils/ActionButton";
import ContentHeader from "../mem-utils/ContentHeader";
import DataTable from "../mem-utils/DataTable";
import StatusChip from "../mem-utils/StatusChip";
import {
  STATUS_LABELS,
  formatDate,
  requestTitle,
} from "../mem-utils/requestUtils";

export default function RequestsContent({
  requests,
  selectedRequestId,
  onSelectRequest,
}) {
  const theme = useTheme();
  const navigate = useNavigate();
  const pendingCount = requests.filter(
    (request) => request.status === "pending",
  ).length;

  const columns = [
    {
      key: "title",
      label: "Solicitud",
      width: "2fr",
      render: (request, selected) => (
        <Typography
          variant="body2"
          sx={{
            color: theme.palette.text.primary,
            fontWeight: selected ? 500 : 400,
          }}
        >
          {requestTitle(request)}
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
      key: "created",
      label: "Fecha",
      render: (request) => (
        <Typography
          variant="body2"
          sx={{ color: theme.palette.text.secondary }}
        >
          {formatDate(request.created)}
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
        title="Solicitudes"
        subtitle={`${requests.length} solicitudes · ${pendingCount} pendientes`}
        action={
          <ActionButton
            icon={TravelExploreIcon}
            onClick={() => navigate("/app/profile/projects#discover")}
          >
            Solicitar acceso
          </ActionButton>
        }
      />

      {requests.length === 0 ? (
        <Typography variant="body2" sx={{ color: theme.palette.text.disabled }}>
          Aún no has solicitado acceso a ningún proyecto.
        </Typography>
      ) : (
        <DataTable
          columns={columns}
          rows={requests}
          selectedId={selectedRequestId}
          onRowClick={(request) => onSelectRequest(request.id)}
          actionLabel="Ver detalles"
        />
      )}
    </>
  );
}
