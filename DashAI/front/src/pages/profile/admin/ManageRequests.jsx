import React, { useCallback, useEffect, useState } from "react";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import * as requestsApi from "../../../api/requests";
import ProfileLayout from "../mem-utils/ProfileLayout";
import ConfirmDialog from "../mem-utils/ConfirmDialog";
import DetailPanel, { DetailSection } from "../mem-utils/DetailPanel";
import RequestSummary from "../mem-utils/RequestSummary";
import { useSession } from "../mem-utils/SessionContext";
import { requestTitle, toMessage } from "../mem-utils/requestUtils";
import ManageRequestsContent from "../utils/ManageRequestsContent";

/**
 * Why the current user cannot approve a pending request, or null. The backend
 * already says whether they can (``can_decide``); this only explains it.
 * Rejecting only needs the request not to be their own.
 */
function lockedReason(request, sessionUser) {
  if (request.can_decide) return null;
  if (request.requester.id === sessionUser.id) {
    return "No puedes decidir tu propia solicitud.";
  }
  if (request.role.uid === "owner") {
    return "Solo un dueño del proyecto o un administrador puede entregar el rol de dueño. Sí puedes rechazarla.";
  }
  return "No se puede aprobar: el proyecto está archivado o la cuenta del solicitante está desactivada. Sí puedes rechazarla.";
}

function RequestReview({ request, onDecide, onClose }) {
  const theme = useTheme();
  const { user: sessionUser } = useSession();
  const [note, setNote] = useState("");
  const [confirm, setConfirm] = useState({ open: false });

  // A note belongs to the request it was written for
  useEffect(() => setNote(""), [request?.id]);

  const askDecision = (decision) => {
    const who = `@${request.requester.username}`;
    const project = `«${request.project.name}»`;
    const noteText = note.trim() ? " Verá la nota que escribiste." : "";
    setConfirm({
      open: true,
      ...(decision === "approve"
        ? {
            title: "Aprobar solicitud",
            message: `${who} recibirá el rol ${request.role.name} en ${project}; si ya tiene un rol mayor, lo conserva.${noteText} Esta decisión no se puede deshacer.`,
            confirmLabel: "Aprobar",
            color: "success",
          }
        : {
            title: "Rechazar solicitud",
            message: `${who} no recibirá acceso a ${project}.${noteText} Esta decisión no se puede deshacer.`,
            confirmLabel: "Rechazar",
            color: "error",
          }),
      onConfirm: () => onDecide(decision, note),
    });
  };

  const pending = request?.status === "pending";
  const locked = pending ? lockedReason(request, sessionUser) : null;
  const canReject = pending && request.requester.id !== sessionUser.id;

  return (
    <DetailPanel
      title={request && requestTitle(request)}
      subtitle={request?.project.name}
      onClose={onClose}
      emptyMessage="Selecciona una solicitud para revisarla."
    >
      {request && (
        <>
          <RequestSummary request={request} />

          {pending && (
            <DetailSection label="Decisión">
              <TextField
                label="Nota para el solicitante (opcional)"
                size="small"
                fullWidth
                multiline
                minRows={2}
                value={note}
                onChange={(event) => setNote(event.target.value)}
                disabled={!canReject}
                inputProps={{ maxLength: 2000 }}
                sx={{ mb: 2 }}
              />
              <Box sx={{ display: "flex", gap: 1 }}>
                <Button
                  variant="contained"
                  size="small"
                  color="success"
                  disableElevation
                  disabled={Boolean(locked)}
                  onClick={() => askDecision("approve")}
                  sx={{ textTransform: "none" }}
                >
                  Aprobar
                </Button>
                <Button
                  variant="outlined"
                  size="small"
                  color="error"
                  disabled={!canReject}
                  onClick={() => askDecision("reject")}
                  sx={{ textTransform: "none" }}
                >
                  Rechazar
                </Button>
              </Box>
              <Typography
                variant="caption"
                sx={{
                  display: "block",
                  mt: 1,
                  color: theme.palette.text.disabled,
                }}
              >
                {locked ??
                  "Al aprobar, el usuario recibe el rol solicitado en el proyecto. Si ya tiene un rol mayor, lo conserva."}
              </Typography>
            </DetailSection>
          )}
        </>
      )}

      <ConfirmDialog
        {...confirm}
        onClose={() => setConfirm((current) => ({ ...current, open: false }))}
      />
    </DetailPanel>
  );
}

export default function ManageRequests() {
  const [requests, setRequests] = useState([]);
  const [pendingOnly, setPendingOnly] = useState(true);
  const [selectedId, setSelectedId] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setRequests(await requestsApi.getRequestQueue());
  }, []);

  useEffect(() => {
    load().catch((e) => setError(toMessage(e)));
  }, [load]);

  const selectedRequest =
    requests.find((request) => request.id === selectedId) ?? null;

  const decide = async (decision, note) => {
    setError("");
    try {
      const updated = await requestsApi.decideRequest(
        selectedId,
        decision,
        note,
      );
      setRequests((current) =>
        current.map((request) =>
          request.id === updated.id ? updated : request,
        ),
      );
    } catch (e) {
      setError(toMessage(e));
      // Someone else may have decided it meanwhile
      load().catch(() => {});
    }
  };

  return (
    <ProfileLayout
      title="Revisar solicitudes"
      subtitle="Revisa las solicitudes de acceso a los proyectos que administras."
      rightPanel={
        <RequestReview
          request={selectedRequest}
          onDecide={decide}
          onClose={() => setSelectedId(null)}
        />
      }
    >
      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      <ManageRequestsContent
        requests={requests}
        pendingOnly={pendingOnly}
        onChangePendingOnly={setPendingOnly}
        selectedRequestId={selectedId}
        onSelectRequest={setSelectedId}
      />
    </ProfileLayout>
  );
}
