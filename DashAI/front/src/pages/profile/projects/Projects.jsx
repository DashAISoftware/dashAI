import React, { useCallback, useEffect, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import Alert from "@mui/material/Alert";
import Link from "@mui/material/Link";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import { getDiscoverProjects } from "../../../api/projects";
import ProfileLayout from "../mem-utils/ProfileLayout";
import DetailPanel, {
  DetailField,
  DetailSection,
} from "../mem-utils/DetailPanel";
import ActionButton from "../mem-utils/ActionButton";
import ProjectMembers from "../mem-utils/ProjectMembers";
import { useProjects } from "../mem-utils/ProjectContext";
import EditProjectDialog from "../mem-utils/EditProjectDialog";
import RequestAccessDialog from "../mem-utils/RequestAccessDialog";
import { toMessage } from "../mem-utils/requestUtils";
import DiscoverProjectsContent from "../utils/DiscoverProjectsContent";
import ProjectsContent from "../utils/ProjectsContent";

function ProjectDetails({ project, onEdit }) {
  const theme = useTheme();
  const { currentProject, selectProject } = useProjects();
  const canManage = project.my_permissions.includes("projects.manage");

  return (
    <>
      <DetailSection label="Información">
        <DetailField label="Creado">
          {new Date(project.created).toLocaleDateString("es-CL")}
        </DetailField>
        <DetailField label="Integrantes">{project.member_count}</DetailField>
        {project.id === currentProject?.id ? (
          <Typography
            variant="caption"
            sx={{
              display: "block",
              mt: 2,
              color: theme.palette.text.disabled,
            }}
          >
            Es el proyecto en el que estás trabajando.
          </Typography>
        ) : (
          <ActionButton
            sx={{ mt: 2 }}
            onClick={() => selectProject(project.id)}
          >
            Trabajar en este proyecto
          </ActionButton>
        )}
        {canManage && (
          <Link
            component="button"
            type="button"
            variant="caption"
            onClick={onEdit}
            underline="hover"
            sx={{ display: "block", mt: 2 }}
          >
            Editar nombre y descripción
          </Link>
        )}
      </DetailSection>

      <DetailSection label="Mi acceso">
        <DetailField label="Rol">
          {project.my_role?.name ?? "Administrador"}
        </DetailField>
        <DetailField label="Permisos">
          {project.my_permissions.length} permisos en este proyecto
        </DetailField>
      </DetailSection>

      <DetailSection label="Integrantes">
        <ProjectMembers project={project} />
      </DetailSection>
    </>
  );
}

function DiscoverDetails({ project, onRequest }) {
  const theme = useTheme();

  return (
    <>
      <DetailSection label="Información">
        <DetailField label="Integrantes">{project.member_count}</DetailField>
        {project.owners.map((owner) => (
          <DetailField key={owner.id} label="Dueño">
            {owner.social_name} (@{owner.username})
          </DetailField>
        ))}
      </DetailSection>

      <DetailSection label="Acceso">
        {project.pending_request_id ? (
          <Typography
            variant="body2"
            sx={{ color: theme.palette.text.secondary }}
          >
            Ya enviaste una solicitud para este proyecto. Puedes seguirla en{" "}
            <Link component={RouterLink} to="/app/profile/requests">
              Mis solicitudes
            </Link>
            .
          </Typography>
        ) : (
          <>
            <ActionButton onClick={onRequest}>Solicitar acceso</ActionButton>
            <Typography
              variant="caption"
              sx={{
                display: "block",
                mt: 1,
                color: theme.palette.text.disabled,
              }}
            >
              Solo ves el nombre, la descripción y los dueños del proyecto. Su
              contenido estará disponible si te aprueban la solicitud.
            </Typography>
          </>
        )}
      </DetailSection>
    </>
  );
}

export default function Projects() {
  const { projects, refresh } = useProjects();
  const [editing, setEditing] = useState(null);
  const [discoverable, setDiscoverable] = useState([]);
  // The row shown in the panel, from either table
  const [selected, setSelected] = useState(null);
  const [requesting, setRequesting] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadDiscoverable = useCallback(async () => {
    setDiscoverable(await getDiscoverProjects());
  }, []);

  useEffect(() => {
    loadDiscoverable().catch((e) => setError(toMessage(e)));
    // Joining or leaving a project moves it between the two tables
  }, [loadDiscoverable, projects]);

  // Read from the lists, so the panel follows refreshes (a new member count)
  // and closes if the project leaves its table
  const mine =
    selected?.kind === "mine"
      ? projects.find((p) => p.id === selected.id)
      : null;
  const other =
    selected?.kind === "other"
      ? discoverable.find((p) => p.id === selected.id)
      : null;
  const project = mine ?? other ?? null;

  const handleSent = (request) => {
    setRequesting(null);
    setNotice(
      `Solicitud enviada a ${request.project.name}. Puedes seguirla en Mis solicitudes.`,
    );
    loadDiscoverable().catch((e) => setError(toMessage(e)));
  };

  return (
    <ProfileLayout
      title="Mis proyectos"
      subtitle="Visualiza los proyectos a los que perteneces, tu nivel de acceso y sus integrantes, o solicita acceso a otros proyectos."
      rightPanel={
        <DetailPanel
          title={project?.name}
          subtitle={project?.description}
          onClose={() => setSelected(null)}
          emptyMessage="Selecciona un proyecto para visualizar información adicional."
        >
          {mine && (
            <ProjectDetails project={mine} onEdit={() => setEditing(mine)} />
          )}
          {other && (
            <DiscoverDetails
              project={other}
              onRequest={() => setRequesting(other)}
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
      {notice && (
        <Alert severity="success" sx={{ mb: 2 }} onClose={() => setNotice("")}>
          {notice}
        </Alert>
      )}

      <ProjectsContent
        selectedProject={mine}
        onSelectProject={(p) => setSelected({ kind: "mine", id: p.id })}
      />

      <DiscoverProjectsContent
        projects={discoverable}
        selectedProjectId={other?.id}
        onSelectProject={(id) => setSelected({ kind: "other", id })}
      />

      <EditProjectDialog
        project={editing}
        onClose={() => setEditing(null)}
        onSaved={async () => {
          setEditing(null);
          // The new name also shows in the project selector
          await refresh();
        }}
      />

      <RequestAccessDialog
        project={requesting}
        onClose={() => setRequesting(null)}
        onSent={handleSent}
      />
    </ProfileLayout>
  );
}
