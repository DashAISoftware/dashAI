import React, { useEffect, useState } from "react";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Checkbox from "@mui/material/Checkbox";
import FormControlLabel from "@mui/material/FormControlLabel";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import * as usersApi from "../../../api/users";
import ProfileLayout from "../mem-utils/ProfileLayout";
import DetailPanel, {
  DetailField,
  DetailSection,
} from "../mem-utils/DetailPanel";
import ManageRolesContent, { SCOPE_LABELS } from "../utils/ManageRolesContent";

// Instance permissions only make sense in a global role
function permissionsFor(role, permissions) {
  return role.scope === "global"
    ? permissions
    : permissions.filter((permission) => !permission.instance);
}

/**
 * Permissions of a role, grouped by category as checkboxes.
 *
 * Editing is not enabled yet: the checkboxes only become editable when
 * `onTogglePermission` is given, which needs a backend route to save the
 * changes. Fixed roles (`is_system`) never are: the backend recomputes their
 * permissions on every startup.
 */
function RoleDetails({ role, permissions, onTogglePermission, onClose }) {
  const theme = useTheme();
  const available = role ? permissionsFor(role, permissions) : [];
  const categories = [
    ...new Set(available.map((permission) => permission.category)),
  ];
  const editable = Boolean(role && !role.is_system && onTogglePermission);

  return (
    <DetailPanel
      title={role?.name}
      subtitle={role && `Alcance: ${SCOPE_LABELS[role.scope]}`}
      onClose={onClose}
      emptyMessage="Selecciona un rol para ver sus permisos."
    >
      {role && (
        <>
          <DetailSection label="Información">
            <DetailField label="Descripción">{role.description}</DetailField>
            <DetailField label="Permisos asignados">
              {role.permissions.length} de {available.length}
            </DetailField>
            <Typography
              variant="caption"
              sx={{
                display: "block",
                mt: 2,
                color: theme.palette.text.disabled,
              }}
            >
              {role.is_system
                ? "Rol fijo: sus permisos se calculan automáticamente y no se pueden modificar."
                : "La edición de roles todavía no está habilitada."}
            </Typography>
          </DetailSection>

          {categories.map((category) => (
            <DetailSection key={category} label={category}>
              {available
                .filter((permission) => permission.category === category)
                .map((permission) => (
                  <FormControlLabel
                    key={permission.uid}
                    disabled={!editable}
                    control={
                      <Checkbox
                        size="small"
                        checked={role.permissions.includes(permission.uid)}
                        onChange={() => onTogglePermission(permission.uid)}
                      />
                    }
                    label={
                      <Box>
                        <Typography variant="body2">
                          {permission.name}
                        </Typography>
                        <Typography
                          variant="caption"
                          sx={{
                            color: theme.palette.text.disabled,
                            fontFamily: '"Geist Mono", monospace',
                          }}
                        >
                          {permission.uid}
                        </Typography>
                      </Box>
                    }
                    sx={{ display: "flex", alignItems: "flex-start", mb: 1 }}
                  />
                ))}
            </DetailSection>
          ))}
        </>
      )}
    </DetailPanel>
  );
}

export default function ManageRoles() {
  const [roles, setRoles] = useState([]);
  const [permissions, setPermissions] = useState([]);
  const [selectedUid, setSelectedUid] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([usersApi.getRoles(), usersApi.getPermissions()])
      .then(([apiRoles, apiPermissions]) => {
        setRoles(apiRoles);
        setPermissions(apiPermissions);
      })
      .catch(() =>
        setError("No se pudieron cargar los roles. Inténtalo nuevamente."),
      );
  }, []);

  const selectedRole = roles.find((role) => role.uid === selectedUid) ?? null;

  return (
    <ProfileLayout
      title="Roles y permisos"
      subtitle="Consulta qué puede hacer cada rol dentro de la instancia y de los proyectos."
      rightPanel={
        <RoleDetails
          role={selectedRole}
          permissions={permissions}
          onClose={() => setSelectedUid(null)}
        />
      }
    >
      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      <ManageRolesContent
        roles={roles}
        selectedRoleUid={selectedUid}
        onSelectRole={setSelectedUid}
      />
    </ProfileLayout>
  );
}
