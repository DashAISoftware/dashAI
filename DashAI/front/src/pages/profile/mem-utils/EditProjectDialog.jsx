import React, { useEffect, useState } from "react";
import PropTypes from "prop-types";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";

import { updateProject } from "../../../api/projects";

const NAME_MAX_LENGTH = 150;
const DESCRIPTION_MAX_LENGTH = 2000;

/**
 * Dialog to change the name and description of a project. Needs
 * `projects.manage` in the project (owners and administrators).
 */
export default function EditProjectDialog({ project, onClose, onSaved }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const open = Boolean(project);

  // Filled when it opens, not on every new `project` object, so a refresh of
  // the lists does not wipe what is being typed
  useEffect(() => {
    if (!project) return;
    setName(project.name);
    setDescription(project.description ?? "");
    setError("");
  }, [project?.id]);

  const handleClose = () => {
    if (!saving) onClose();
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!name.trim()) {
      setError("El nombre es obligatorio.");
      return;
    }
    setSaving(true);
    try {
      const updated = await updateProject(project.id, {
        name: name.trim(),
        description: description.trim() || null,
      });
      await onSaved(updated);
    } catch {
      setError("No se pudo guardar el proyecto. Inténtalo nuevamente.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onClose={handleClose} fullWidth maxWidth="xs">
      <form onSubmit={handleSubmit} noValidate>
        <DialogTitle>Editar proyecto</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            fullWidth
            margin="dense"
            label="Nombre"
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              setError("");
            }}
            error={Boolean(error)}
            helperText={error || " "}
            inputProps={{ maxLength: NAME_MAX_LENGTH }}
          />
          <TextField
            fullWidth
            multiline
            minRows={2}
            margin="dense"
            label="Descripción (opcional)"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            inputProps={{ maxLength: DESCRIPTION_MAX_LENGTH }}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={handleClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" variant="contained" disabled={saving}>
            Guardar
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}

EditProjectDialog.propTypes = {
  // The project to edit; the dialog is open while it is set
  project: PropTypes.shape({
    id: PropTypes.number.isRequired,
    name: PropTypes.string.isRequired,
    description: PropTypes.string,
  }),
  onClose: PropTypes.func.isRequired,
  onSaved: PropTypes.func.isRequired,
};
