import React from "react";
import PropTypes from "prop-types";
import { Navigate, Outlet } from "react-router-dom";

import RequireAuth from "./RequireAuth";
import { useProjects } from "./ProjectContext";
import { useSession } from "./SessionContext";
import useCanAccess from "./useCanAccess";

/**
 * Route guard for views that need a specific permission. Without a session
 * it behaves like RequireAuth; with a session but without the permission it
 * sends the user to their profile with a notice.
 *
 * With ``orInAnyProject``, having that project permission in at least one
 * project is also enough (see useCanAccess).
 *
 * Only hides the UI; the backend must also enforce permissions on every
 * endpoint.
 */
export default function RequirePermission({
  permission,
  orInAnyProject,
  children,
}) {
  const { isAuthenticated, loading } = useSession();
  const { loading: projectsLoading } = useProjects();
  const canAccess = useCanAccess();

  if (loading) return null;
  if (!isAuthenticated) return <RequireAuth />;
  // The projects are needed to know the permissions inside them
  if (orInAnyProject && projectsLoading) return null;

  if (!canAccess({ permission, orInAnyProject })) {
    return (
      <Navigate
        to="/app/profile"
        replace
        state={{ notice: "No tienes permisos para acceder a esa sección." }}
      />
    );
  }

  return children ?? <Outlet />;
}

RequirePermission.propTypes = {
  permission: PropTypes.string.isRequired,
  orInAnyProject: PropTypes.string,
  children: PropTypes.node,
};
