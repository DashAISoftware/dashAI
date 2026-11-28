import React, { useCallback, useEffect, useState } from "react";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import * as requestsApi from "../../../api/requests";
import ProfileLayout from "../mem-utils/ProfileLayout";
import DetailPanel, { DetailSection } from "../mem-utils/DetailPanel";
import RequestSummary from "../mem-utils/RequestSummary";
import { useProjects } from "../mem-utils/ProjectContext";
import { requestTitle, toMessage } from "../mem-utils/requestUtils";
import RequestsContent from "../utils/RequestsContent";

function RequestDetails({ request, onCancel, onClose }) {
  const theme = useTheme();

  return (
    <DetailPanel
      title={request && requestTitle(request)}
      subtitle={request?.project.name}
      onClose={onClose}
      emptyMessage="Selecciona una solicitud para visualizar información adicional."
    >
      {request && (
        <>
          <RequestSummary request={request} />

          {request.status === "pending" && (
            <DetailSection label="Acciones">
              <Button
                variant="outlined"
                size="small"
                color="error"
                onClick={onCancel}
                sx={{ textTransform: "none" }}
              >
                Cancelar solicitud
              </Button>
              <Typography
                variant="caption"
                sx={{
                  display: "block",
                  mt: 1,
                  color: theme.palette.text.disabled,
                }}
              >
                Mientras esté pendiente puedes retirarla y enviar otra.
              </Typography>
            </DetailSection>
          )}
        </>
      )}
    </DetailPanel>
  );
}

export default function Requests() {
  const { refresh: refreshProjects } = useProjects();
  const [requests, setRequests] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setRequests(await requestsApi.getMyRequests());
  }, []);

  useEffect(() => {
    load().catch((e) => setError(toMessage(e)));
    // A request may have been approved since the projects were loaded
    refreshProjects().catch(() => {});
  }, [load, refreshProjects]);

  const selectedRequest =
    requests.find((request) => request.id === selectedId) ?? null;

  const cancelSelected = async () => {
    setError("");
    try {
      const updated = await requestsApi.cancelRequest(selectedId);
      setRequests((current) =>
        current.map((request) =>
          request.id === updated.id ? updated : request,
        ),
      );
    } catch (e) {
      setError(toMessage(e));
    }
  };

  return (
    <ProfileLayout
      title="Mis solicitudes"
      subtitle="Consulta las solicitudes de acceso a proyectos que has enviado."
      rightPanel={
        <RequestDetails
          request={selectedRequest}
          onCancel={cancelSelected}
          onClose={() => setSelectedId(null)}
        />
      }
    >
      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      <RequestsContent
        requests={requests}
        selectedRequestId={selectedId}
        onSelectRequest={setSelectedId}
      />
    </ProfileLayout>
  );
}
