import React, { useEffect, useState } from "react";
import PropTypes from "prop-types";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";

import { createRequest } from "../../../api/requests";
import { getPermissions, getRoles } from "../../../api/users";
import RolePermissionList from "./RolePermissionList";
import { toMessage } from "./requestUtils";

const REASON_MAX_LENGTH = 2000;

/**
 * Dialog to ask for a role in a project the user is not in. The reviewers see
 * the role, its permissions and the reason.
 */
export default function RequestAccessDialog({ project, onClose, onSent }) {
  const [roles, setRoles] = useState([]);
  // The permission catalog (code, readable name and module), in its order
  const [catalog, setCatalog] = useState([]);
  const [roleUid, setRoleUid] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const open = Boolean(project);

  useEffect(() => {
    if (!open) return;
    setRoleUid("");
    setReason("");
    setError("");
    getRoles()
      .then((all) => {
        // From the smallest role to the biggest; the smallest is the default
        const projectRoles = all
          .filter((role) => role.scope === "project")
          .sort((a, b) => a.permissions.length - b.permissions.length);
        setRoles(projectRoles);
        setRoleUid(projectRoles[0]?.uid ?? "");
      })
      .catch((e) => setError(toMessage(e)));
    // Without the catalog the codes are shown, so a failure here is not an error
    getPermissions()
      .then(setCatalog)
      .catch(() => setCatalog([]));
  }, [open, project?.id]);

  const role = roles.find((r) => r.uid === roleUid) ?? null;

  const handleClose = () => {
    if (!saving) onClose();
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!reason.trim()) {
      setError("Cuéntale a los revisores por qué necesitas el acceso.");
      return;
    }
    setSaving(true);
    try {
      const request = await createRequest(project.id, roleUid, reason.trim());
      onSent(request);
    } catch (e) {
      setError(toMessage(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onClose={handleClose} fullWidth maxWidth="sm">
      <form onSubmit={handleSubmit} noValidate>
        <DialogTitle>Solicitar acceso a {project?.name}</DialogTitle>
        <DialogContent>
          <TextField
            select
            fullWidth
            margin="dense"
            label="Rol"
            value={roleUid}
            onChange={(event) => setRoleUid(event.target.value)}
            helperText={role?.description || " "}
          >
            {roles.map((r) => (
              <MenuItem key={r.uid} value={r.uid}>
                {r.name}
              </MenuItem>
            ))}
          </TextField>

          {role && (
            <RolePermissionList
              role={role}
              catalog={catalog}
              sx={{ mt: 1, mb: 2 }}
            />
          )}

          <TextField
            fullWidth
            multiline
            minRows={3}
            margin="dense"
            label="Motivo"
            value={reason}
            onChange={(event) => {
              setReason(event.target.value);
              setError("");
            }}
            error={Boolean(error)}
            helperText={
              error ||
              "Los dueños del proyecto o un revisor de la instancia decidirán la solicitud."
            }
            inputProps={{ maxLength: REASON_MAX_LENGTH }}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={handleClose} disabled={saving}>
            Cancelar
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={saving || !roleUid}
          >
            Enviar solicitud
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}

RequestAccessDialog.propTypes = {
  // The project to ask for; the dialog is open while it is set
  project: PropTypes.object,
  onClose: PropTypes.func.isRequired,
  onSent: PropTypes.func.isRequired,
};
