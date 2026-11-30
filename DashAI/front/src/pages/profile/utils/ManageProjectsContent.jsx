import React from "react";
import Box from "@mui/material/Box";
import ToggleButton from "@mui/material/ToggleButton";
import ToggleButtonGroup from "@mui/material/ToggleButtonGroup";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import ContentHeader from "../mem-utils/ContentHeader";
import DataTable from "../mem-utils/DataTable";
import StatusChip from "../mem-utils/StatusChip";

const FILTERS = {
  all: () => true,
  active: (project) => !project.is_archived,
  archived: (project) => project.is_archived,
};

export default function ManageProjectsContent({
  projects,
  filter,
  onChangeFilter,
  selectedProjectId,
  onSelectProject,
}) {
  const theme = useTheme();
  const archivedCount = projects.filter((p) => p.is_archived).length;
  const rows = projects.filter(FILTERS[filter]);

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
      key: "is_archived",
      label: "Estado",
      render: (project) => (
        <StatusChip status={project.is_archived ? "Archivado" : "Activo"} />
      ),
    },
  ];

  return (
    <>
      <ContentHeader
        title="Proyectos de la instancia"
        subtitle={`${projects.length} proyectos · ${archivedCount} archivados`}
        action={
          <ToggleButtonGroup
            size="small"
            exclusive
            value={filter}
            onChange={(event, value) => {
              if (value) onChangeFilter(value);
            }}
          >
            <ToggleButton value="all" sx={{ textTransform: "none" }}>
              Todos
            </ToggleButton>
            <ToggleButton value="active" sx={{ textTransform: "none" }}>
              Activos
            </ToggleButton>
            <ToggleButton value="archived" sx={{ textTransform: "none" }}>
              Archivados
            </ToggleButton>
          </ToggleButtonGroup>
        }
      />

      {rows.length === 0 ? (
        <Typography variant="body2" sx={{ color: theme.palette.text.disabled }}>
          No hay proyectos en esta vista.
        </Typography>
      ) : (
        <DataTable
          columns={columns}
          rows={rows}
          selectedId={selectedProjectId}
          onRowClick={(project) => onSelectProject(project.id)}
          actionLabel="Gestionar"
        />
      )}
    </>
  );
}
