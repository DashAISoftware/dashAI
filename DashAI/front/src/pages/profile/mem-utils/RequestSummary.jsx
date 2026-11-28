import React from "react";
import PropTypes from "prop-types";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import { DetailField, DetailSection } from "./DetailPanel";
import StatusChip from "./StatusChip";
import { STATUS_LABELS, formatDate } from "./requestUtils";

function Paragraph({ children }) {
  const theme = useTheme();

  return (
    <Typography
      variant="body2"
      sx={{
        color: theme.palette.text.secondary,
        lineHeight: 1.6,
        whiteSpace: "pre-wrap",
      }}
    >
      {children}
    </Typography>
  );
}

Paragraph.propTypes = {
  children: PropTypes.node,
};

/**
 * Detail sections shared by the requester's and the reviewer's views of a
 * request: who asks for what, why, and how it was resolved.
 */
export default function RequestSummary({ request }) {
  const theme = useTheme();
  const decided = ["approved", "rejected"].includes(request.status);

  return (
    <>
      <DetailSection label="Información">
        <DetailField label="Proyecto">{request.project.name}</DetailField>
        <DetailField label="Solicitante">
          {request.requester.social_name} (@{request.requester.username})
        </DetailField>
        {request.status === "pending" && (
          <DetailField label="Rol actual">
            {request.current_role?.name ?? "No es integrante"}
          </DetailField>
        )}
        <DetailField label="Rol solicitado">{request.role.name}</DetailField>
        <DetailField label="Fecha">{formatDate(request.created)}</DetailField>
        <DetailField label="Estado">
          <StatusChip status={STATUS_LABELS[request.status]} />
        </DetailField>
      </DetailSection>

      <DetailSection label="Permisos del rol solicitado">
        {request.role_permissions.map((permission) => (
          <Typography
            key={permission}
            variant="body2"
            sx={{
              py: 0.5,
              color: theme.palette.text.secondary,
              fontFamily: '"Geist Mono", monospace',
              fontSize: "0.8rem",
            }}
          >
            {permission}
          </Typography>
        ))}
      </DetailSection>

      <DetailSection label="Motivo">
        <Paragraph>{request.reason}</Paragraph>
      </DetailSection>

      {decided && (
        <DetailSection label="Resolución">
          <DetailField label="Revisada por">
            {request.reviewer?.social_name ?? "Cuenta eliminada"}
          </DetailField>
          <DetailField label="Fecha">
            {formatDate(request.reviewed_at)}
          </DetailField>
          {request.review_note && <Paragraph>{request.review_note}</Paragraph>}
        </DetailSection>
      )}
    </>
  );
}

RequestSummary.propTypes = {
  request: PropTypes.object.isRequired,
};
