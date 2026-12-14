import React, { useCallback, useEffect, useState } from "react";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import * as usersApi from "../../../api/users";
import ConfirmDialog from "../mem-utils/ConfirmDialog";
import ProfileLayout from "../mem-utils/ProfileLayout";
import DetailPanel, {
  DetailField,
  DetailSection,
} from "../mem-utils/DetailPanel";
import StatusChip from "../mem-utils/StatusChip";
import { useSession } from "../mem-utils/SessionContext";
import ManageUsersContent from "../utils/ManageUsersContent";

const MESSAGES = {
  "The administration account keeps its role and access":
    "La cuenta de administración conserva siempre su rol y su acceso.",
  "You cannot change your own role or access":
    "No puedes cambiar tu propio rol ni tu acceso.",
  "That role grants permissions you do not have":
    "No puedes gestionar cuentas con más permisos que los tuyos.",
  "You do not have permission to perform this action":
    "No tienes permiso para realizar esta acción.",
};

function toMessage(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && MESSAGES[detail]) return MESSAGES[detail];
  return "No se pudo completar la acción. Inténtalo nuevamente.";
}

/**
 * Translate an account from the API into the shape the table uses.
 */
function toRow(apiUser) {
  return {
    id: apiUser.id,
    nickname: apiUser.username,
    socialName: apiUser.social_name,
    email: apiUser.email,
    globalRole: apiUser.global_role.name,
    globalRoleUid: apiUser.global_role.uid,
    active: apiUser.is_active,
    isSystem: apiUser.is_system,
    projects: apiUser.projects,
  };
}

/**
 * Why the role and access of ``user`` cannot be changed, or null. The backend
 * checks the same rules; this only avoids useless errors.
 */
function lockedReason(user, sessionUser) {
  if (user.isSystem) {
    return "La cuenta de administración conserva siempre su rol y su acceso.";
  }
  if (user.id === sessionUser.id) {
    return "No puedes cambiar tu propio rol ni tu acceso.";
  }
  return null;
}

function UserDetails({ user, roles, onChange, onClose }) {
  const theme = useTheme();
  const { user: sessionUser } = useSession();

  const locked = user ? lockedReason(user, sessionUser) : null;
  // Role and access changes are asked first; the dialog keeps its texts
  // while it closes
  const [confirm, setConfirm] = useState({ open: false });

  const askRoleChange = (roleUid) => {
    if (roleUid === user.globalRoleUid) return;
    const role = roles.find((candidate) => candidate.uid === roleUid);
    setConfirm({
      open: true,
      title: "Cambiar rol global",
      message: `@${user.nickname} pasará de ${user.globalRole} a ${
        role?.name ?? roleUid
      }.${role?.description ? ` ${role.name}: ${role.description}` : ""}`,
      confirmLabel: "Cambiar rol",
      color: "primary",
      onConfirm: () => onChange({ global_role_uid: roleUid }),
    });
  };

  const askAccessChange = () =>
    setConfirm({
      open: true,
      ...(user.active
        ? {
            title: "Desactivar cuenta",
            message: `@${user.nickname} no podrá iniciar sesión y sus sesiones abiertas se cerrarán. Conserva sus datos y proyectos, y puedes reactivarla después.`,
            confirmLabel: "Desactivar",
            color: "error",
          }
        : {
            title: "Reactivar cuenta",
            message: `@${user.nickname} podrá volver a iniciar sesión, con el mismo rol y proyectos que tenía.`,
            confirmLabel: "Reactivar",
            color: "primary",
          }),
      onConfirm: () => onChange({ is_active: !user.active }),
    });

  return (
    <DetailPanel
      title={user?.socialName}
      subtitle={user?.email}
      onClose={onClose}
      emptyMessage="Selecciona un usuario para gestionar su cuenta."
    >
      {user && (
        <>
          <DetailSection label="Información">
            <DetailField label="Nickname">@{user.nickname}</DetailField>
            <DetailField label="Estado">
              <StatusChip status={user.active ? "Activo" : "Inactivo"} />
            </DetailField>
          </DetailSection>

          <DetailSection label="Rol global">
            <TextField
              select
              size="small"
              fullWidth
              value={user.globalRoleUid}
              onChange={(event) => askRoleChange(event.target.value)}
              disabled={Boolean(locked)}
              helperText={
                locked ?? "Define el acceso del usuario a toda la instancia."
              }
            >
              {roles.map((role) => (
                <MenuItem key={role.uid} value={role.uid}>
                  {role.name}
                </MenuItem>
              ))}
            </TextField>
          </DetailSection>

          <DetailSection label="Proyectos">
            {user.projects.length === 0 ? (
              <Typography
                variant="body2"
                sx={{ color: theme.palette.text.disabled }}
              >
                No pertenece a ningún proyecto.
              </Typography>
            ) : (
              user.projects.map((project) => (
                <DetailField key={project.id} label={project.name}>
                  {project.role.name}
                </DetailField>
              ))
            )}
          </DetailSection>

          <DetailSection label="Acceso">
            <Button
              variant="outlined"
              size="small"
              color={user.active ? "error" : "primary"}
              disabled={Boolean(locked)}
              onClick={askAccessChange}
              sx={{ textTransform: "none" }}
            >
              {user.active ? "Desactivar cuenta" : "Reactivar cuenta"}
            </Button>
            <Typography
              variant="caption"
              sx={{
                display: "block",
                mt: 1,
                color: theme.palette.text.disabled,
              }}
            >
              Una cuenta desactivada no puede iniciar sesión y sus sesiones
              abiertas se cierran, pero conserva sus datos y proyectos.
            </Typography>
          </DetailSection>
        </>
      )}

      <ConfirmDialog
        {...confirm}
        onClose={() => setConfirm((current) => ({ ...current, open: false }))}
      />
    </DetailPanel>
  );
}

export default function ManageUsers() {
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const [apiUsers, apiRoles] = await Promise.all([
      usersApi.getUsers(),
      usersApi.getRoles(),
    ]);
    setUsers(apiUsers.map(toRow));
    setRoles(apiRoles.filter((role) => role.scope === "global"));
  }, []);

  useEffect(() => {
    load().catch((e) => setError(toMessage(e)));
  }, [load]);

  const selectedUser = users.find((user) => user.id === selectedId) ?? null;

  const updateSelectedUser = async (changes) => {
    setError("");
    try {
      const updated = toRow(
        await usersApi.changeUserAccess(selectedId, changes),
      );
      setUsers((current) =>
        current.map((user) => (user.id === updated.id ? updated : user)),
      );
    } catch (e) {
      setError(toMessage(e));
    }
  };

  return (
    <ProfileLayout
      title="Gestionar usuarios"
      subtitle="Administra las cuentas de la instancia, su rol global y su acceso."
      rightPanel={
        <UserDetails
          user={selectedUser}
          roles={roles}
          onChange={updateSelectedUser}
          onClose={() => setSelectedId(null)}
        />
      }
    >
      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      <ManageUsersContent
        users={users}
        selectedUserId={selectedId}
        onSelectUser={setSelectedId}
      />
    </ProfileLayout>
  );
}
