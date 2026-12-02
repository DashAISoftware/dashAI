"""The project the default test member works in.

Model sessions and notebooks belong to a project: the API creates them in
the one given as the ``project_id`` query parameter, and those written
straight to the database need one too, or only administrators reach them.
"""

from sqlalchemy import select

from DashAI.back.dependencies.database.models import (
    Project,
    Role,
    User,
    UserRoleProject,
)

MEMBER_USERNAME = "testmember"
PROJECT_NAME = "Member project"


def member_project_id(client) -> int:
    """Return the project the default member owns, creating it the first time.

    It is written straight to the database, so the client stays logged in as
    whoever it was. Administrators reach it too, through ``projects.oversee``.
    """
    with client.app.container["session_factory"]() as db:
        member = db.execute(
            select(User).where(User.username == MEMBER_USERNAME)
        ).scalar_one()
        existing = db.execute(
            select(Project.id).where(
                Project.name == PROJECT_NAME, Project.created_by_id == member.id
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        owner = db.execute(select(Role).where(Role.uid == "owner")).scalar_one()
        project = Project(name=PROJECT_NAME, created_by_id=member.id)
        db.add(project)
        db.flush()
        db.add(
            UserRoleProject(user_id=member.id, project_id=project.id, role_id=owner.id)
        )
        db.commit()
        return project.id
