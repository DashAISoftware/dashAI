import React, { useEffect, useState } from "react";
import PropTypes from "prop-types";
import Typography from "@mui/material/Typography";
import { useTheme } from "@mui/material/styles";

import { getPermissions } from "../../../api/users";
import { DetailField, DetailSection } from "./DetailPanel";
import RolePermissionList from "./RolePermissionList";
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
  // The permission catalog (code, readable name and module), in its order
  const [catalog, setCatalog] = useState([]);
  const decided = ["approved", "rejected"].includes(request.status);

  useEffect(() => {
    // Without the catalog the codes are shown, so a failure here is not an error
    getPermissions()
      .then(setCatalog)
      .catch(() => setCatalog([]));
  }, []);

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
        <RolePermissionList
          role={{
            name: request.role.name,
            permissions: request.role_permissions,
          }}
          catalog={catalog}
        />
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
