import React, { useEffect, useRef } from "react";
import { useLocation } from "react-router-dom";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import ContentHeader from "../mem-utils/ContentHeader";
import DataTable from "../mem-utils/DataTable";
import StatusChip from "../mem-utils/StatusChip";

// Links to "/app/profile/projects#discover" scroll down to this table
const DISCOVER_ANCHOR = "discover";

/**
 * Projects of the instance the user is not in, to ask to join them. Shows
 * only what the backend gives for that: name, description, size and owners.
 */
export default function DiscoverProjectsContent({
  projects,
  selectedProjectId,
  onSelectProject,
}) {
  const theme = useTheme();
  const { hash } = useLocation();
  const anchorRef = useRef(null);

  useEffect(() => {
    if (hash === `#${DISCOVER_ANCHOR}`) {
      anchorRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [hash]);

  const columns = [
    {
      key: "name",
      label: "Proyecto",
      width: "2fr",
      render: (project, selected) => (
        <Box sx={{ minWidth: 0 }}>
          <Typography
            variant="body2"
            noWrap
            sx={{
              color: theme.palette.text.primary,
              fontWeight: selected ? 500 : 400,
            }}
          >
            {project.name}
          </Typography>
          {project.description && (
            <Typography
              variant="caption"
              noWrap
              component="div"
              sx={{ color: theme.palette.text.disabled }}
            >
              {project.description}
            </Typography>
          )}
        </Box>
      ),
    },
    {
      key: "owners",
      label: "Dueños",
      render: (project) => (
        <Typography
          variant="body2"
          noWrap
          sx={{ color: theme.palette.text.secondary }}
        >
          {project.owners.map((owner) => owner.social_name).join(", ")}
        </Typography>
      ),
    },
    {
      key: "member_count",
      label: "Integrantes",
      render: (project) => project.member_count,
    },
    {
      key: "request",
      label: "Solicitud",
      render: (project) =>
        project.pending_request_id ? <StatusChip status="Pendiente" /> : "—",
    },
  ];

  const count = projects.length;

  return (
    <Box
      ref={anchorRef}
      id={DISCOVER_ANCHOR}
      sx={{ mt: 6, scrollMarginTop: 16 }}
    >
      <ContentHeader
        title="Descubrir proyectos"
        subtitle={
          count === 1
            ? "1 proyecto de la instancia al que puedes solicitar acceso"
            : `${count} proyectos de la instancia a los que puedes solicitar acceso`
        }
      />

      {count === 0 ? (
        <Typography
          variant="body2"
          sx={{ color: theme.palette.text.secondary, py: 4 }}
        >
          No hay otros proyectos activos en la instancia.
        </Typography>
      ) : (
        <DataTable
          columns={columns}
          rows={projects}
          selectedId={selectedProjectId}
          onRowClick={(project) => onSelectProject(project.id)}
          actionLabel="Ver detalles"
        />
      )}
    </Box>
  );
}
