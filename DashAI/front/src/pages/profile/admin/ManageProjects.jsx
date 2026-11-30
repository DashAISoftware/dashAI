import React, { useCallback, useEffect, useState } from "react";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import * as projectsApi from "../../../api/projects";
import ProfileLayout from "../mem-utils/ProfileLayout";
import DetailPanel, {
  DetailField,
  DetailSection,
} from "../mem-utils/DetailPanel";
import EditProjectDialog from "../mem-utils/EditProjectDialog";
import ProjectMembers from "../mem-utils/ProjectMembers";
import { useProjects } from "../mem-utils/ProjectContext";
import StatusChip from "../mem-utils/StatusChip";
import ManageProjectsContent from "../utils/ManageProjectsContent";

const MESSAGES = {
  "Project not found": "El proyecto no existe.",
  "The project is already archived": "El proyecto ya estaba archivado.",
  "The project is not archived": "El proyecto no está archivado.",
  "You do not have permission to perform this action":
    "No tienes permiso para realizar esta acción.",
};

function toMessage(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && MESSAGES[detail]) return MESSAGES[detail];
  return "No se pudo completar la acción. Inténtalo nuevamente.";
}

function ArchiveSection({ project, onConfirm }) {
  const theme = useTheme();
  const [confirming, setConfirming] = useState(false);

  // Asking again for every project, and every time it is archived or
  // restored: otherwise a confirmed archive would still be pending after
  // restoring
  useEffect(() => setConfirming(false), [project.id, project.is_archived]);

  if (project.is_archived) {
    return (
      <DetailSection label="Estado">
        <Button
          variant="outlined"
          size="small"
          onClick={() => onConfirm(false)}
          sx={{ textTransform: "none" }}
        >
          Restaurar proyecto
        </Button>
        <Typography
          variant="caption"
          sx={{ display: "block", mt: 1, color: theme.palette.text.disabled }}
        >
          Sus integrantes recuperan el acceso con los mismos roles.
        </Typography>
      </DetailSection>
    );
  }

  return (
    <DetailSection label="Estado">
      {confirming ? (
        <Box sx={{ display: "flex", gap: 1 }}>
          <Button
            variant="contained"
            size="small"
            color="error"
            disableElevation
            onClick={() => onConfirm(true)}
            sx={{ textTransform: "none" }}
          >
            Confirmar archivo
          </Button>
          <Button
            size="small"
            onClick={() => setConfirming(false)}
            sx={{ textTransform: "none" }}
          >
            Cancelar
          </Button>
        </Box>
      ) : (
        <Button
          variant="outlined"
          size="small"
          color="error"
          onClick={() => setConfirming(true)}
          sx={{ textTransform: "none" }}
        >
          Archivar proyecto
        </Button>
      )}
      <Typography
        variant="caption"
        sx={{ display: "block", mt: 1, color: theme.palette.text.disabled }}
      >
        Sus integrantes pierden el acceso hasta que se restaure, y sus
        solicitudes pendientes se rechazan. No se borra nada.
      </Typography>
    </DetailSection>
  );
}

function ProjectDetails({ project, access, onEdit, onArchive, onChange }) {
  return (
    <>
      <DetailSection label="Información">
        <DetailField label="Creado">
          {new Date(project.created).toLocaleDateString("es-CL")}
        </DetailField>
        <DetailField label="Estado">
          <StatusChip status={project.is_archived ? "Archivado" : "Activo"} />
        </DetailField>
        <Button
          variant="outlined"
          size="small"
          onClick={onEdit}
          sx={{ mt: 2, textTransform: "none" }}
        >
          Editar nombre y descripción
        </Button>
      </DetailSection>

      <DetailSection label={`Integrantes (${project.member_count})`}>
        {access && (
          <ProjectMembers
            key={project.id}
            project={access}
            onChange={onChange}
          />
        )}
      </DetailSection>

      <ArchiveSection project={project} onConfirm={onArchive} />
    </>
  );
}

export default function ManageProjects() {
  const { refresh: refreshMyProjects } = useProjects();
  const [projects, setProjects] = useState([]);
  const [filter, setFilter] = useState("all");
  const [selectedId, setSelectedId] = useState(null);
  // The administrator's access to the selected project, as the backend
  // computes it, which the members list needs
  const [access, setAccess] = useState(null);
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setProjects(await projectsApi.getAllProjects());
  }, []);

  useEffect(() => {
    load().catch((e) => setError(toMessage(e)));
  }, [load]);

  useEffect(() => {
    setAccess(null);
    if (selectedId === null) return;
    projectsApi
      .getProject(selectedId)
      .then(setAccess)
      .catch((e) => setError(toMessage(e)));
  }, [selectedId]);

  const selectedProject =
    projects.find((project) => project.id === selectedId) ?? null;

  const archive = async (archived) => {
    setError("");
    try {
      await projectsApi.setProjectArchived(selectedId, archived);
      // The administrator may be a member: their own list changes too
      await Promise.all([load(), refreshMyProjects()]);
    } catch (e) {
      setError(toMessage(e));
    }
  };

  const handleSaved = async (updated) => {
    setEditing(null);
    setAccess(updated);
    await Promise.all([load(), refreshMyProjects()]);
  };

  return (
    <ProfileLayout
      title="Gestionar proyectos"
      subtitle="Consulta todos los proyectos de la instancia, gestiona sus integrantes y archívalos o restáuralos."
      rightPanel={
        <DetailPanel
          title={selectedProject?.name}
          subtitle={selectedProject?.description}
          onClose={() => setSelectedId(null)}
          emptyMessage="Selecciona un proyecto para gestionarlo."
        >
          {selectedProject && (
            <ProjectDetails
              project={selectedProject}
              access={access}
              onEdit={() => setEditing(selectedProject)}
              onArchive={archive}
              onChange={load}
            />
          )}
        </DetailPanel>
      }
    >
      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      <ManageProjectsContent
        projects={projects}
        filter={filter}
        onChangeFilter={setFilter}
        selectedProjectId={selectedId}
        onSelectProject={setSelectedId}
      />
      <EditProjectDialog
        project={editing}
        onClose={() => setEditing(null)}
        onSaved={handleSaved}
      />
    </ProfileLayout>
  );
}
