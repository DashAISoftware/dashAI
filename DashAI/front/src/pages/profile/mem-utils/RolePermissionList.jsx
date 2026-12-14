import React from "react";
import PropTypes from "prop-types";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

/**
 * Groups a role's permission codes by module (Datos, Modelos, ...) with their
 * readable names, in the catalog's order. Codes missing from the catalog, or
 * all of them if it could not be read, go in a last group without a module.
 */
function groupByModule(permissionUids, catalog) {
  const groups = [];
  const byModule = {};
  catalog
    .filter((permission) => permissionUids.includes(permission.uid))
    .forEach((permission) => {
      if (!byModule[permission.category]) {
        byModule[permission.category] = {
          module: permission.category,
          names: [],
        };
        groups.push(byModule[permission.category]);
      }
      byModule[permission.category].names.push(permission.name);
    });
  const known = new Set(catalog.map((permission) => permission.uid));
  const unknown = permissionUids.filter((uid) => !known.has(uid));
  if (unknown.length > 0) groups.push({ module: null, names: unknown });
  return groups;
}

/**
 * The permissions of a role, by module, inside a bordered box. Used wherever
 * a project role is chosen, so the choice is made by what the role allows
 * and not only by its name.
 */
export default function RolePermissionList({ role, catalog, sx }) {
  const theme = useTheme();
  const groups = groupByModule(role.permissions, catalog);

  return (
    <Box
      sx={{
        p: 1.5,
        maxHeight: 240,
        overflow: "auto",
        border: `1px solid ${theme.palette.divider}`,
        borderRadius: 1,
        ...sx,
      }}
    >
      <Typography variant="caption" sx={{ color: theme.palette.text.disabled }}>
        Permisos de {role.name} ({role.permissions.length})
      </Typography>
      {groups.map((group) => (
        <Box key={group.module ?? "other"} sx={{ mt: 1 }}>
          {group.module && (
            <Typography
              variant="body2"
              sx={{ color: theme.palette.text.primary, fontWeight: 600 }}
            >
              {group.module}
            </Typography>
          )}
          {group.names.map((name) => (
            <Typography
              key={name}
              variant="body2"
              sx={{ color: theme.palette.text.secondary, pl: 1.5 }}
            >
              {name}
            </Typography>
          ))}
        </Box>
      ))}
    </Box>
  );
}

RolePermissionList.propTypes = {
  role: PropTypes.shape({
    name: PropTypes.string.isRequired,
    permissions: PropTypes.arrayOf(PropTypes.string).isRequired,
  }).isRequired,
  // The permission catalog from /role/permissions, in its order; may be empty
  catalog: PropTypes.arrayOf(
    PropTypes.shape({
      uid: PropTypes.string.isRequired,
      name: PropTypes.string.isRequired,
      category: PropTypes.string.isRequired,
    }),
  ).isRequired,
  sx: PropTypes.object,
};
