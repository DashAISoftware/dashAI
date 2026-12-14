import React, { useCallback, useEffect, useState } from "react";
import PropTypes from "prop-types";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import InputAdornment from "@mui/material/InputAdornment";
import Link from "@mui/material/Link";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";
import PersonRemoveOutlinedIcon from "@mui/icons-material/PersonRemoveOutlined";

import * as projectsApi from "../../../api/projects";
import { getPermissions, getRoles } from "../../../api/users";
import ConfirmDialog from "./ConfirmDialog";
import RolePermissionList from "./RolePermissionList";
import { useProjects } from "./ProjectContext";
import { useSession } from "./SessionContext";

// Project roles, as defined in the backend catalog (DashAI/back/auth/catalog.py)
const PROJECT_ROLES = [
  { uid: "owner", name: "Dueño" },
  { uid: "manager", name: "Gestor" },
  { uid: "collaborator", name: "Colaborador" },
  { uid: "reader", name: "Lector" },
];

const MESSAGES = {
  "User not found": "No existe una cuenta activa con ese nickname.",
  "That user is already a member of the project":
    "Esa persona ya es integrante del proyecto.",
  "A project must keep at least one owner":
    "El proyecto debe conservar al menos un dueño.",
  "Only an owner can change who owns the project":
    "Solo un dueño puede dar o quitar el rol de dueño.",
  "You do not have permission to perform this action":
    "No tienes permiso para realizar esta acción.",
};

function toMessage(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && MESSAGES[detail]) return MESSAGES[detail];
  return "No se pudo completar la acción. Inténtalo nuevamente.";
}

/**
 * Members of a project. Anyone in the project sees the list; changing roles,
 * removing and adding people needs ``projects.manage``, and the owner role
 * can only be given or taken by an owner or an administrator. The backend
 * checks the same rules; hiding the controls only avoids useless errors.
 */
export default function ProjectMembers({ project, onChange }) {
  const theme = useTheme();
  const { user, can } = useSession();
  const { refresh } = useProjects();
  const [members, setMembers] = useState([]);
  const [error, setError] = useState("");
  const [username, setUsername] = useState("");
  // Least privilege by default: giving more access has to be a choice
  const [newRole, setNewRole] = useState("reader");
  const [busy, setBusy] = useState(false);
  // Description and permissions of each project role, by uid, and the
  // permission catalog; without them the roles are shown by name only
  const [roleDetails, setRoleDetails] = useState({});
  const [catalog, setCatalog] = useState([]);
  const [showPermissions, setShowPermissions] = useState(false);
  // Role changes and removals are asked first; the dialog keeps its texts
  // while it closes
  const [confirm, setConfirm] = useState({ open: false });

  const canManage = project.my_permissions.includes("projects.manage");
  const canHandleOwners =
    project.my_role?.uid === "owner" || can("projects.oversee");
  const assignableRoles = PROJECT_ROLES.filter(
    (role) => canHandleOwners || role.uid !== "owner",
  );

  useEffect(() => {
    if (!canManage) return;
    getRoles()
      .then((all) =>
        setRoleDetails(
          Object.fromEntries(
            all
              .filter((role) => role.scope === "project")
              .map((role) => [role.uid, role]),
          ),
        ),
      )
      .catch(() => setRoleDetails({}));
    getPermissions()
      .then(setCatalog)
      .catch(() => setCatalog([]));
  }, [canManage]);

  const roleName = (uid) =>
    PROJECT_ROLES.find((role) => role.uid === uid)?.name ?? uid;

  // Each option shows the role's description under its name, so the role is
  // chosen by what it allows; the closed field shows only the name
  const roleOptions = assignableRoles.map((role) => (
    <MenuItem
      key={role.uid}
      value={role.uid}
      sx={{ display: "block", whiteSpace: "normal", maxWidth: 360 }}
    >
      <Typography variant="body2">{role.name}</Typography>
      {roleDetails[role.uid]?.description && (
        <Typography
          variant="caption"
          sx={{ color: theme.palette.text.secondary }}
        >
          {roleDetails[role.uid].description}
        </Typography>
      )}
    </MenuItem>
  ));

  const selectedRole = roleDetails[newRole];

  const loadMembers = useCallback(async () => {
    setMembers(await projectsApi.getMembers(project.id));
  }, [project.id]);

  useEffect(() => {
    setError("");
    loadMembers().catch((e) => setError(toMessage(e)));
  }, [loadMembers]);

  // Runs a change, then reloads the members and the project list (the member
  // count, or the project itself if the user left it). After leaving, the
  // members can no longer be read, so only the project list is reloaded
  const run = async (action, { left = false } = {}) => {
    setBusy(true);
    setError("");
    try {
      await action();
      await Promise.all([
        left ? null : loadMembers(),
        refresh(),
        onChange ? onChange() : null,
      ]);
      return true;
    } catch (e) {
      setError(toMessage(e));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const projectName = project.name ? `«${project.name}»` : "el proyecto";

  const askRoleChange = (member, isMe, roleUid) => {
    if (roleUid === member.role.uid) return;
    setConfirm({
      open: true,
      title: "Cambiar rol",
      message: `@${member.username} pasará de ${member.role.name} a ${roleName(
        roleUid,
      )} en ${projectName}.${
        isMe
          ? " Es tu propio rol: si lo bajas, puedes perder la gestión del proyecto."
          : ""
      }`,
      confirmLabel: "Cambiar rol",
      color: "primary",
      onConfirm: () =>
        run(() =>
          projectsApi.changeMemberRole(project.id, member.user_id, roleUid),
        ),
    });
  };

  const askRemove = (member, isMe) =>
    setConfirm({
      open: true,
      title: isMe ? "Salir del proyecto" : "Quitar integrante",
      message: isMe
        ? `Perderás el acceso a ${projectName}. Para volver, tendrás que solicitar acceso o que te agreguen de nuevo.`
        : `@${member.username} perderá el acceso a ${projectName}. Podrás agregarle de nuevo más tarde.`,
      confirmLabel: isMe ? "Salir" : "Quitar",
      color: "error",
      onConfirm: () =>
        run(() => projectsApi.removeMember(project.id, member.user_id), {
          left: isMe,
        }),
    });

  // The field shows "@" as a prefix, so a typed "@" is not part of the nickname
  const nickname = username.trim().replace(/^@+/, "");

  const handleAdd = async (event) => {
    event.preventDefault();
    if (!nickname) return;
    const added = await run(() =>
      projectsApi.addMember(project.id, nickname, newRole),
    );
    if (added) setUsername("");
  };

  return (
    <Box>
      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>
          {error}
        </Alert>
      )}

      {members.map((member) => {
        const isMe = member.user_id === user?.id;
        const isOwner = member.role.uid === "owner";
        const canEditThis = canManage && (canHandleOwners || !isOwner);
        // Anyone can leave; removing others needs projects.manage
        const canRemove = isMe || canEditThis;

        return (
          <Box
            key={member.user_id}
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 1,
              py: 1,
              borderBottom: `1px solid ${theme.palette.divider}`,
            }}
          >
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Typography variant="body2" noWrap>
                {member.social_name}
                {isMe && " (tú)"}
              </Typography>
              <Typography
                variant="caption"
                noWrap
                sx={{ color: theme.palette.text.secondary }}
              >
                @{member.username}
              </Typography>
            </Box>

            {canEditThis ? (
              <TextField
                select
                size="small"
                value={member.role.uid}
                disabled={busy}
                onChange={(event) =>
                  askRoleChange(member, isMe, event.target.value)
                }
                SelectProps={{ renderValue: roleName }}
                sx={{ minWidth: 130 }}
              >
                {roleOptions}
              </TextField>
            ) : (
              <Typography
                variant="body2"
                sx={{ color: theme.palette.text.secondary }}
              >
                {member.role.name}
              </Typography>
            )}

            {canRemove && (
              <Tooltip title={isMe ? "Salir del proyecto" : "Quitar"}>
                <span>
                  <IconButton
                    size="small"
                    disabled={busy}
                    aria-label={isMe ? "Salir del proyecto" : "Quitar"}
                    onClick={() => askRemove(member, isMe)}
                  >
                    <PersonRemoveOutlinedIcon fontSize="small" />
                  </IconButton>
                </span>
              </Tooltip>
            )}
          </Box>
        );
      })}

      {canManage && (
        <>
          <Box
            component="form"
            onSubmit={handleAdd}
            noValidate
            sx={{ display: "flex", gap: 1, mt: 3, flexWrap: "wrap" }}
          >
            <TextField
              size="small"
              label="Nickname"
              placeholder="nickname"
              value={username}
              disabled={busy}
              onChange={(event) => setUsername(event.target.value)}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">@</InputAdornment>
                ),
              }}
              sx={{ flex: 1, minWidth: 140 }}
            />
            <TextField
              select
              size="small"
              label="Rol"
              value={newRole}
              disabled={busy}
              onChange={(event) => setNewRole(event.target.value)}
              SelectProps={{ renderValue: roleName }}
              sx={{ minWidth: 130 }}
            >
              {roleOptions}
            </TextField>
            <Button
              type="submit"
              variant="outlined"
              disabled={busy || !nickname}
            >
              Agregar
            </Button>
          </Box>
          {selectedRole && (
            <Box sx={{ mt: 1 }}>
              <Typography
                variant="caption"
                sx={{ color: theme.palette.text.secondary }}
              >
                {selectedRole.name}: {selectedRole.description}{" "}
                <Link
                  component="button"
                  type="button"
                  variant="caption"
                  onClick={() => setShowPermissions((shown) => !shown)}
                >
                  {showPermissions ? "Ocultar permisos" : "Ver permisos"}
                </Link>
              </Typography>
              {showPermissions && (
                <RolePermissionList
                  role={selectedRole}
                  catalog={catalog}
                  sx={{ mt: 1 }}
                />
              )}
            </Box>
          )}
        </>
      )}

      <ConfirmDialog
        {...confirm}
        onClose={() => setConfirm((current) => ({ ...current, open: false }))}
      />
    </Box>
  );
}

ProjectMembers.propTypes = {
  project: PropTypes.shape({
    id: PropTypes.number.isRequired,
    name: PropTypes.string,
    my_role: PropTypes.shape({ uid: PropTypes.string }),
    my_permissions: PropTypes.arrayOf(PropTypes.string).isRequired,
  }).isRequired,
  // Called after every change, for views that show other data about the
  // members (such as the administration list)
  onChange: PropTypes.func,
};
