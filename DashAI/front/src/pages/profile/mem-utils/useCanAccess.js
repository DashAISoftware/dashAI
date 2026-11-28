import { useCallback } from "react";

import { useProjects } from "./ProjectContext";
import { useSession } from "./SessionContext";

/**
 * Returns ``canAccess({ permission, orInAnyProject })``, which tells whether
 * the user may see a view: no requirement, the global ``permission``, or the
 * project permission ``orInAnyProject`` in at least one of their projects.
 *
 * The last one is for views shared by instance roles and project roles, such
 * as the request queue, reviewed by ``requests.review`` and by the owners of
 * each project (``projects.manage``).
 *
 * Only hides the UI; the backend enforces the same rules.
 */
export default function useCanAccess() {
  const { can } = useSession();
  const { projects } = useProjects();

  return useCallback(
    ({ permission, orInAnyProject } = {}) => {
      if (!permission && !orInAnyProject) return true;
      if (permission && can(permission)) return true;
      return (
        Boolean(orInAnyProject) &&
        projects.some((project) =>
          project.my_permissions.includes(orInAnyProject),
        )
      );
    },
    [can, projects],
  );
}
