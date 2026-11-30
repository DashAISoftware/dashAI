/**
 * Static instance-wide data used by the administration views until they are
 * connected to the backend. Permissions and roles mirror the catalog in
 * DashAI/back/auth/catalog.py, so keep both in sync.
 */

export const GLOBAL_ROLES = ["Administrador", "Miembro"];
export const PROJECT_ROLES = ["Dueño", "Gestor", "Colaborador", "Lector"];

// `instance` permissions only make sense in a global role
export const PERMISSIONS = [
  { uid: "datasets.read", category: "Datos", description: "Ver datasets" },
  {
    uid: "datasets.write",
    category: "Datos",
    description: "Crear y modificar datasets",
  },
  {
    uid: "datasets.delete",
    category: "Datos",
    description: "Eliminar datasets",
  },
  {
    uid: "datasets.export",
    category: "Datos",
    description: "Descargar datasets",
  },
  { uid: "notebooks.read", category: "Datos", description: "Ver notebooks" },
  {
    uid: "notebooks.write",
    category: "Datos",
    description: "Crear y modificar notebooks",
  },
  {
    uid: "models.read",
    category: "Modelos",
    description: "Ver sesiones y resultados",
  },
  {
    uid: "models.write",
    category: "Modelos",
    description: "Crear y modificar sesiones de modelos y pipelines",
  },
  {
    uid: "models.execute",
    category: "Modelos",
    description: "Entrenar modelos, ejecutar predicciones y explicaciones",
  },
  {
    uid: "models.delete",
    category: "Modelos",
    description: "Eliminar sesiones, runs y pipelines",
  },
  {
    uid: "generative.read",
    category: "Generativo",
    description: "Ver sesiones generativas",
  },
  {
    uid: "generative.execute",
    category: "Generativo",
    description: "Usar modelos generativos, incluidas las consultas RAG",
  },
  {
    uid: "generative.delete",
    category: "Generativo",
    description: "Eliminar sesiones generativas",
  },
  {
    uid: "documents.read",
    category: "Documentos",
    description: "Ver documentos",
  },
  {
    uid: "documents.write",
    category: "Documentos",
    description: "Subir, extraer y configurar documentos",
  },
  {
    uid: "documents.index",
    category: "Documentos",
    description: "Indexar documentos para RAG",
  },
  {
    uid: "documents.export",
    category: "Documentos",
    description: "Descargar documentos",
  },
  {
    uid: "documents.delete",
    category: "Documentos",
    description: "Eliminar documentos",
  },
  {
    uid: "projects.manage",
    category: "Proyecto",
    description: "Gestionar miembros y roles del proyecto",
  },
  {
    uid: "projects.oversee",
    category: "Instancia",
    description: "Gestionar todos los proyectos de la instancia",
    instance: true,
  },
  {
    uid: "users.manage",
    category: "Instancia",
    description: "Gestionar usuarios",
    instance: true,
  },
  {
    uid: "requests.review",
    category: "Instancia",
    description: "Revisar solicitudes de acceso",
    instance: true,
  },
  {
    uid: "roles.manage",
    category: "Instancia",
    description: "Gestionar roles y permisos",
    instance: true,
  },
  {
    uid: "instance.manage",
    category: "Instancia",
    description: "Gestionar plugins y actualizaciones",
    instance: true,
  },
];

const ALL_PERMISSIONS = PERMISSIONS.map((permission) => permission.uid);
const PROJECT_PERMISSIONS = PERMISSIONS.filter(
  (permission) => !permission.instance,
).map((permission) => permission.uid);

// `system` roles are fixed: their permissions follow a rule and cannot be
// edited. The others start with these defaults and can be changed.
export const MOCK_ROLES = [
  {
    id: "ROLE-ADMIN",
    name: "Administrador",
    scope: "Global",
    system: true,
    description: "Administra la instancia y accede a todos los proyectos.",
    permissions: ALL_PERMISSIONS,
  },
  {
    id: "ROLE-MEMBER",
    name: "Miembro",
    scope: "Global",
    system: false,
    description: "Usuario de la organización sin privilegios de gestión.",
    // Transitional, see the note in catalog.py
    permissions: PROJECT_PERMISSIONS.filter((uid) => uid !== "projects.manage"),
  },
  {
    id: "ROLE-OWNER",
    name: "Dueño",
    scope: "Proyecto",
    system: true,
    description: "Control total del proyecto, incluidos sus integrantes.",
    permissions: PROJECT_PERMISSIONS,
  },
  {
    id: "ROLE-MANAGER",
    name: "Gestor",
    scope: "Proyecto",
    system: false,
    description:
      "Crea y edita los recursos del proyecto, sin gestionar integrantes.",
    permissions: PROJECT_PERMISSIONS.filter((uid) => uid !== "projects.manage"),
  },
  {
    id: "ROLE-COLLABORATOR",
    name: "Colaborador",
    scope: "Proyecto",
    system: false,
    description:
      "Trabaja con los recursos del proyecto, sin eliminarlos ni descargarlos.",
    permissions: PROJECT_PERMISSIONS.filter(
      (uid) =>
        !uid.endsWith(".delete") &&
        !uid.endsWith(".export") &&
        uid !== "projects.manage",
    ),
  },
  {
    id: "ROLE-READER",
    name: "Lector",
    scope: "Proyecto",
    system: true,
    description: "Solo puede consultar el contenido del proyecto.",
    permissions: PROJECT_PERMISSIONS.filter((uid) => uid.endsWith(".read")),
  },
];
