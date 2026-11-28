/**
 * Shared pieces of the request views ("Mis solicitudes" and the review queue).
 */

// Labels of the request statuses, also used as StatusChip values
export const STATUS_LABELS = {
  pending: "Pendiente",
  approved: "Aprobada",
  rejected: "Rechazada",
  cancelled: "Cancelada",
};

const MESSAGES = {
  "Project not found": "El proyecto no existe o fue archivado.",
  "Request not found": "La solicitud no existe o ya no puedes verla.",
  "Unknown project role": "El rol solicitado no existe.",
  "You already have that access": "Ya tienes ese acceso en el proyecto.",
  "You already have a pending request for this project":
    "Ya tienes una solicitud pendiente para este proyecto.",
  "This request was already decided": "Esta solicitud ya fue resuelta.",
  "You cannot decide your own request":
    "No puedes decidir tu propia solicitud.",
  "The project is archived": "El proyecto está archivado.",
  "The requester's account is disabled":
    "La cuenta del solicitante está desactivada.",
  "Only an owner can change who owns the project":
    "Solo un dueño del proyecto o un administrador puede entregar el rol de dueño.",
};

/**
 * Message to show for a failed request call.
 */
export function toMessage(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && MESSAGES[detail]) return MESSAGES[detail];
  return "No se pudo completar la acción. Inténtalo nuevamente.";
}

export function formatDate(value) {
  return value ? new Date(value).toLocaleDateString("es-CL") : "—";
}

/**
 * Short title of a request. ``current_role`` is the requester's role now, not
 * when they asked, so it only describes the change while still pending.
 */
export function requestTitle(request) {
  if (request.status !== "pending") return `Acceso como ${request.role.name}`;
  return request.current_role
    ? `Cambiar de ${request.current_role.name} a ${request.role.name}`
    : `Unirse como ${request.role.name}`;
}
