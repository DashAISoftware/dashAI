import logging
import pathlib
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    false,
    text,
    true,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Mapped, mapped_column, relationship

from DashAI.back.core.enums.metrics import LevelEnum, SplitEnum
from DashAI.back.core.enums.plugin_tags import PluginTag
from DashAI.back.core.enums.status import (
    ConverterStatus,
    DatafileStatus,
    DatasetStatus,
    ExplainerStatus,
    ExplorerStatus,
    NodeRunStatus,
    PipelineRunStatus,
    PluginStatus,
    PredictionStatus,
    ReportStatus,
    RunStatus,
)

logger = logging.getLogger(__name__)


naming_convention = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=naming_convention)
Base = declarative_base(metadata=metadata)


class Folder(Base):
    """A folder grouping datasets in the sidebar.

    A folder belongs to the project it was created in, and its name is unique
    inside it. Folders without a project are universal, like universal
    datasets: every project lists them and only administrators change them.
    Folders that predate projects are universal.
    """

    __tablename__ = "folder"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_folder_project_id_name"),
        # SQLite treats every NULL as distinct, so the constraint above does not
        # stop two universal folders from sharing a name; this index does
        Index(
            "uq_folder_no_project_name",
            "name",
            unique=True,
            sqlite_where=text("project_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("project.id", ondelete="RESTRICT"), nullable=True
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )

    datasets: Mapped[List["Dataset"]] = relationship(back_populates="folder")


class User(Base):
    """
    Account of a person using a multi-user DashAI instance.

    The global role (instance-wide access) lives in `global_role_id`; roles
    inside each project live in `UserRoleProject`.
    """

    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Unique public handle (shown as "@username" in the app)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # Profile data edited by the user
    social_name: Mapped[str] = mapped_column(String(100), nullable=False)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    github: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    linkedin: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Data managed by the organization (read-only for the user)
    legal_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    organization: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    position: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Access
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    # The administration account created on the first start. It cannot be
    # deleted, deactivated or lose its role, so the instance always keeps an
    # administrator
    is_system: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    global_role_id: Mapped[int] = mapped_column(
        ForeignKey("role.id", ondelete="RESTRICT"), nullable=False
    )
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # Every session token carries this number; increasing it invalidates all
    # of the user's tokens (log out everywhere, password change, deactivation)
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    created: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )

    global_role: Mapped["Role"] = relationship("Role", back_populates="users")
    project_roles: Mapped[List["UserRoleProject"]] = relationship(
        "UserRoleProject",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class Permission(Base):
    """
    A single action that can be granted, identified by a stable `uid`
    such as "datasets.write" or "users.manage".
    """

    __tablename__ = "permission"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Groups permissions in the UI ("Datos", "Modelos", "Instancia", ...)
    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    roles: Mapped[List["Role"]] = relationship(
        "Role",
        secondary="role_permission",
        back_populates="permissions",
    )


class Role(Base):
    """
    Named set of permissions. `scope` says where the role applies: "global"
    roles are assigned through `User.global_role_id`, "project" roles through
    `UserRoleProject`. System roles cannot be edited or deleted.
    """

    __tablename__ = "role"
    __table_args__ = (
        CheckConstraint("scope IN ('global', 'project')", name="role_scope"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    is_system: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    permissions: Mapped[List["Permission"]] = relationship(
        "Permission",
        secondary="role_permission",
        back_populates="roles",
    )
    users: Mapped[List["User"]] = relationship("User", back_populates="global_role")
    project_assignments: Mapped[List["UserRoleProject"]] = relationship(
        "UserRoleProject", back_populates="role"
    )


class RolePermission(Base):
    __tablename__ = "role_permission"

    role_id: Mapped[int] = mapped_column(
        ForeignKey("role.id", ondelete="CASCADE"),
        primary_key=True,
    )

    permission_id: Mapped[int] = mapped_column(
        ForeignKey("permission.id", ondelete="CASCADE"),
        primary_key=True,
    )


class UserRoleProject(Base):
    """
    Membership of a user in a project, with exactly one project role.
    Instance-wide access is not stored here but in `User.global_role_id`.
    """

    __tablename__ = "user_role_project"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"),
        primary_key=True,
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"),
        primary_key=True,
    )
    # A role still assigned to a member cannot be deleted
    role_id: Mapped[int] = mapped_column(
        ForeignKey("role.id", ondelete="RESTRICT"),
        nullable=False,
    )

    created: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    user: Mapped["User"] = relationship("User", back_populates="project_roles")
    role: Mapped["Role"] = relationship("Role", back_populates="project_assignments")
    project: Mapped["Project"] = relationship("Project", back_populates="members")


class Project(Base):
    """
    Shared workspace that groups the resources a team works on.
    Ownership is the "owner" project role in `UserRoleProject`.
    """

    __tablename__ = "project"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_archived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("user.id", ondelete="SET NULL"), nullable=True
    )

    created: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )

    created_by: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[created_by_id]
    )
    members: Mapped[List["UserRoleProject"]] = relationship(
        "UserRoleProject",
        back_populates="project",
        cascade="all, delete-orphan",
    )


class ProjectRequest(Base):
    """
    A user asks for a role in a project: to join it, or to change the role
    they already have there. The project's managers or an instance reviewer
    approve it (the membership is created or changed) or reject it.
    """

    __tablename__ = "project_request"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled')",
            name="project_request_status",
        ),
        # One open request per person and project
        Index(
            "uq_project_request_pending",
            "project_id",
            "requester_id",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    requester_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    # The project role asked for
    role_id: Mapped[int] = mapped_column(
        ForeignKey("role.id", ondelete="RESTRICT"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )

    # Who decided, when and why; empty while pending
    reviewer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("user.id", ondelete="SET NULL"), nullable=True
    )
    review_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    created: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    project: Mapped["Project"] = relationship("Project")
    requester: Mapped["User"] = relationship("User", foreign_keys=[requester_id])
    reviewer: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[reviewer_id]
    )
    role: Mapped["Role"] = relationship("Role")


class Dataset(Base):
    """
    A dataset belongs to one project, and its name is unique inside it.
    Datasets without a project are "universal": they predate projects, every
    user can see them and only an administrator can change them. New datasets
    always belong to a project.
    """

    __tablename__ = "dataset"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_dataset_project_id_name"),
        # SQLite treats every NULL as distinct, so the constraint above does not
        # stop two universal datasets with the same name; this index does
        Index(
            "uq_dataset_universal_name",
            "name",
            unique=True,
            sqlite_where=text("project_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    # A project that still has datasets cannot be deleted, so their files on
    # disk are never left without a row pointing to them
    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("project.id", ondelete="RESTRICT"), nullable=True
    )
    huey_id: Mapped[str] = mapped_column(String, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=True)
    total_columns: Mapped[int] = mapped_column(Integer, nullable=True)
    folder_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("folder.id", ondelete="SET NULL"), nullable=True
    )

    notebooks: Mapped[List["Notebook"]] = relationship(
        cascade="all, delete-orphan", back_populates="dataset"
    )
    model_sessions: Mapped[List["ModelSession"]] = relationship(
        "ModelSession", cascade="all, delete-orphan", back_populates="dataset"
    )
    predictions: Mapped[List["Prediction"]] = relationship(
        "Prediction", cascade="all, delete-orphan", back_populates="dataset"
    )
    folder: Mapped[Optional["Folder"]] = relationship(back_populates="datasets")

    status: Mapped[Enum] = mapped_column(
        Enum(DatasetStatus), nullable=False, default=DatasetStatus.NOT_STARTED
    )

    def set_status_as_delivered(self) -> None:
        """
        Update the status of the dataset to delivered and set last_modified to now.
        """
        self.status = DatasetStatus.DELIVERED
        self.last_modified = datetime.now()

    def set_status_as_started(self) -> None:
        """
        Update the status of the dataset to started and set created to now.

        Unlike ``Run`` or ``Explorer``, this table has no ``start_time`` /
        ``end_time`` columns, so there is nothing to stamp beyond the timestamps
        it does declare. Assigning them anyway only set an attribute on the
        instance that was dropped at commit and read back as missing.
        """
        self.status = DatasetStatus.STARTED
        self.created = datetime.now()

    def set_status_as_finished(self) -> None:
        """
        Update the status of the dataset to finished and set last_modified to now.
        """
        self.status = DatasetStatus.FINISHED
        self.last_modified = datetime.now()

    def set_status_as_error(self) -> None:
        """
        Update the status of the dataset to error.
        """
        self.status = DatasetStatus.ERROR


class ModelSession(Base):
    """
    Table to store all the information about a model session.

    A session belongs to the project it was created in, and its name is
    unique inside it. Sessions without a project predate projects and were
    built on universal datasets; only administrators reach them.
    """

    __tablename__ = "model_session"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_model_session_project_id_name"),
        # SQLite treats every NULL as distinct, so the constraint above does not
        # stop two sessions without a project from sharing a name; this index does
        Index(
            "uq_model_session_no_project_name",
            "name",
            unique=True,
            sqlite_where=text("project_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("dataset.id"))
    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("project.id", ondelete="RESTRICT"), nullable=True
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    task_name: Mapped[str] = mapped_column(String, nullable=False)
    input_columns: Mapped[str] = mapped_column(JSON, nullable=False)
    output_columns: Mapped[str] = mapped_column(JSON, nullable=False)

    # Metrics per split
    train_metrics: Mapped[list[str]] = mapped_column(JSON, nullable=True)
    validation_metrics: Mapped[list[str]] = mapped_column(JSON, nullable=True)
    test_metrics: Mapped[list[str]] = mapped_column(JSON, nullable=True)

    evaluation_strategy: Mapped[str] = mapped_column(String, nullable=False)
    splits: Mapped[str] = mapped_column(JSON, nullable=False)
    preprocessing: Mapped[dict] = mapped_column(JSON, nullable=True)
    input_column_refs: Mapped[list] = mapped_column(JSON, nullable=True)
    preprocessing_status: Mapped[str] = mapped_column(
        String, nullable=False, default="ready", server_default="ready"
    )
    preprocessing_error: Mapped[str] = mapped_column(String, nullable=True)
    preprocessing_artifacts_path: Mapped[str] = mapped_column(String, nullable=True)
    # The Huey task id PreprocessingJob was enqueued with — lets the frontend
    # track this specific job via the same shared job-polling mechanism the
    # Job Queue widget uses (useJobTracker/startJobPolling), instead of
    # polling preprocessing_status on its own separate timer. Keeping both
    # "is it done" signals on the same underlying poll loop is what keeps
    # them from ever drifting out of sync with each other.
    preprocessing_job_id: Mapped[str] = mapped_column(String, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    runs: Mapped[List["Run"]] = relationship(
        "Run", cascade="all, delete-orphan", back_populates="model_session"
    )
    dataset = relationship("Dataset", back_populates="model_sessions")


class Run(Base):
    __tablename__ = "run"
    """
    Table to store all the information about a specific run of a model.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    model_session_id: Mapped[int] = mapped_column(
        ForeignKey("model_session.id", ondelete="CASCADE")
    )
    huey_id: Mapped[str] = mapped_column(String, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    # model and parameters
    model_name: Mapped[str] = mapped_column(String)
    parameters: Mapped[JSON] = mapped_column(JSON)
    split_indexes: Mapped[str] = mapped_column(JSON, nullable=True)
    # optimizer
    optimizer_name: Mapped[str] = mapped_column(String)
    optimizer_parameters: Mapped[JSON] = mapped_column(JSON)
    nested: Mapped[JSON] = mapped_column(JSON, nullable=True)
    plot_history_path: Mapped[str] = mapped_column(String, nullable=True)
    plot_slice_path: Mapped[str] = mapped_column(String, nullable=True)
    plot_contour_path: Mapped[str] = mapped_column(String, nullable=True)
    plot_importance_path: Mapped[str] = mapped_column(String, nullable=True)
    # goal metrics
    goal_metric: Mapped[str] = mapped_column(String)
    # artifacts
    artifacts: Mapped[str] = mapped_column(JSON, nullable=True)
    # metadata
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(String, nullable=True)
    run_path: Mapped[str] = mapped_column(String, nullable=True)
    status: Mapped[Enum] = mapped_column(
        Enum(RunStatus), nullable=False, default=RunStatus.NOT_STARTED
    )
    delivery_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    start_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    model_session = relationship("ModelSession", back_populates="runs")
    predictions = relationship(
        "Prediction", cascade="all, delete-orphan", back_populates="run"
    )
    metrics = relationship("Metric", cascade="all, delete-orphan", back_populates="run")

    def set_status_as_delivered(self) -> None:
        """Update the status of the run to delivered and set delivery_time to now."""
        self.status = RunStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status of the run to started and set start_time to now."""
        self.status = RunStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status of the run to finished and set end_time to now."""
        self.status = RunStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self) -> None:
        """Update the status of the run to error."""
        self.status = RunStatus.ERROR


class Prediction(Base):
    __tablename__ = "prediction"
    """
    Table to store all the information about a specific prediction.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id", ondelete="CASCADE"))
    dataset_id: Mapped[int] = mapped_column(ForeignKey("dataset.id"), nullable=True)
    split: Mapped[str] = mapped_column(String, nullable=True)
    huey_id: Mapped[str] = mapped_column(String, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    results_path: Mapped[str] = mapped_column(String, nullable=True)
    status: Mapped[Enum] = mapped_column(
        Enum(PredictionStatus), nullable=False, default=PredictionStatus.NOT_STARTED
    )
    delivery_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    start_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)

    # Relationships
    run: Mapped["Run"] = relationship("Run", back_populates="predictions")
    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="predictions")

    def set_status_as_delivered(self) -> None:
        """Update the status of the prediction to delivered and set
        delivery_time to now."""
        self.status = PredictionStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status of the prediction to started and set start_time to now."""
        self.status = PredictionStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status of the prediction to finished and set end_time to now."""
        self.status = PredictionStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self) -> None:
        """Update the status of the prediction to error."""
        self.status = PredictionStatus.ERROR


class Metric(Base):
    __tablename__ = "metric"
    """
    Table to store all the information related to a metric
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("run.id", ondelete="CASCADE"), index=True
    )
    split: Mapped[SplitEnum] = mapped_column(Enum(SplitEnum), nullable=False)
    level: Mapped[LevelEnum] = mapped_column(Enum(LevelEnum), nullable=False)

    name: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    std_value: Mapped[float] = mapped_column(Float, nullable=True)
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    fold_index: Mapped[int] = mapped_column(Integer, nullable=True)
    inner_fold_index: Mapped[int] = mapped_column(Integer, nullable=True)

    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, index=True
    )

    # Relationships
    run: Mapped["Run"] = relationship("Run", back_populates="metrics")


class Plugin(Base):
    __tablename__ = "plugin"
    """
    Table to store all the information related to a plugin
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    author: Mapped[str] = mapped_column(String, nullable=False)
    verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    installed_version: Mapped[str] = mapped_column(String, nullable=False)
    lastest_version: Mapped[str] = mapped_column(String, nullable=False)
    tags: Mapped[List["Tag"]] = relationship(
        back_populates="plugin", cascade="all, delete", lazy="selectin"
    )
    status: Mapped[Enum] = mapped_column(
        Enum(PluginStatus), nullable=False, default=PluginStatus.REGISTERED
    )
    summary: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=False)
    description_content_type: Mapped[str] = mapped_column(String, nullable=False)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )


class Tag(Base):
    __tablename__ = "tag"
    """
    Table to store all the tags related to a plugin
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    plugin: Mapped["Plugin"] = relationship(back_populates="tags")
    plugin_id: Mapped[int] = mapped_column(ForeignKey("plugin.id"))
    name: Mapped[Enum] = mapped_column(Enum(PluginTag), nullable=False)


class GlobalExplainer(Base):
    __tablename__ = "global_explainer"
    """
    Table to store all the information about a global explainer.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True, nullable=True)
    run_id: Mapped[int] = mapped_column(nullable=False)
    huey_id: Mapped[str] = mapped_column(String, nullable=True)
    explainer_name: Mapped[str] = mapped_column(String, nullable=False)
    explanation_path: Mapped[str] = mapped_column(String, nullable=True)
    plot_path: Mapped[str] = mapped_column(String, nullable=True)
    plot_overrides: Mapped[JSON] = mapped_column(JSON, nullable=True)
    parameters: Mapped[JSON] = mapped_column(JSON)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    status: Mapped[Enum] = mapped_column(
        Enum(ExplainerStatus), nullable=False, default=ExplainerStatus.NOT_STARTED
    )

    def set_status_as_delivered(self) -> None:
        """Update the status of the global explainer to delivered and set delivery_time
        to now."""
        self.status = ExplainerStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status of the global explainer to started and set start_time
        to now."""
        self.status = ExplainerStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status of the global explainer to finished and set end_time
        to now."""
        self.status = ExplainerStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self) -> None:
        """Update the status of the global explainer to error."""
        self.status = ExplainerStatus.ERROR


class Report(Base):
    __tablename__ = "report"
    """
    Table to store an evaluation report of a run. One row covers every
    evaluation partition; the artifacts carry one group per partition.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("run.id", ondelete="CASCADE"), nullable=False
    )
    huey_id: Mapped[str] = mapped_column(String, nullable=True)
    report_name: Mapped[str] = mapped_column(String, nullable=False)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=True)
    artifacts_path: Mapped[str] = mapped_column(String, nullable=True)
    plot_overrides: Mapped[JSON] = mapped_column(JSON, nullable=True)
    created: Mapped[DateTime] = mapped_column(
        DateTime, default=datetime.now, nullable=True
    )
    status: Mapped[Enum] = mapped_column(
        Enum(ReportStatus), nullable=False, default=ReportStatus.NOT_STARTED
    )

    def set_status_as_delivered(self) -> None:
        """Update the status of the report to delivered."""
        self.status = ReportStatus.DELIVERED

    def set_status_as_started(self) -> None:
        """Update the status of the report to started."""
        self.status = ReportStatus.STARTED

    def set_status_as_finished(self) -> None:
        """Update the status of the report to finished."""
        self.status = ReportStatus.FINISHED

    def set_status_as_error(self) -> None:
        """Update the status of the report to error."""
        self.status = ReportStatus.ERROR


class LocalExplainer(Base):
    __tablename__ = "local_explainer"
    """
    Table to store all the information about a local explainer.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True, nullable=True)
    run_id: Mapped[int] = mapped_column(nullable=False)
    huey_id: Mapped[str] = mapped_column(String, nullable=True)
    explainer_name: Mapped[str] = mapped_column(String, nullable=False)
    dataset_id: Mapped[int] = mapped_column(nullable=False)
    explanation_path: Mapped[str] = mapped_column(String, nullable=True)
    plots_path: Mapped[str] = mapped_column(String, nullable=True)
    plot_overrides: Mapped[JSON] = mapped_column(JSON, nullable=True)
    input_dataset_path: Mapped[str] = mapped_column(String, nullable=True)
    parameters: Mapped[JSON] = mapped_column(JSON)
    fit_parameters: Mapped[JSON] = mapped_column(JSON)
    scope: Mapped[JSON] = mapped_column(JSON)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    status: Mapped[Enum] = mapped_column(
        Enum(ExplainerStatus), nullable=False, default=ExplainerStatus.NOT_STARTED
    )

    def set_status_as_delivered(self) -> None:
        """Update the status of the local explainer to delivered and set delivery_time
        to now.
        """
        self.status = ExplainerStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status of the local explainer to started and set start_time
        to now.
        """
        self.status = ExplainerStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status of the local explainer to finished and set end_time
        to now.
        """
        self.status = ExplainerStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self) -> None:
        """Update the status of the local explainer to error."""
        self.status = ExplainerStatus.ERROR


class GenerativeProcess(Base):
    __tablename__ = "generative_process"
    """
    Table to store all the information about a specific process of a generative model.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    # metadata
    session_id: Mapped[int] = mapped_column(
        ForeignKey("generative_session.id", ondelete="CASCADE")
    )
    status: Mapped[Enum] = mapped_column(
        Enum(RunStatus), nullable=False, default=RunStatus.NOT_STARTED
    )
    delivery_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    start_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)

    session = relationship("GenerativeSession", back_populates="processes")
    input = relationship(
        "ProcessData",
        primaryjoin=(
            "and_("
            "GenerativeProcess.id == ProcessData.process_id, "
            "ProcessData.is_input == True)"
        ),
        lazy="selectin",
        order_by="ProcessData.id",
        overlaps="output,process",
    )
    output = relationship(
        "ProcessData",
        primaryjoin=(
            "and_("
            "GenerativeProcess.id == ProcessData.process_id, "
            "ProcessData.is_input == False)"
        ),
        lazy="selectin",
        order_by="ProcessData.id",
        overlaps="input,process",
    )

    def set_status_as_delivered(self) -> None:
        """
        Update the status of the run to delivered and set delivery_time
        to now.
        """
        self.status = RunStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status of the process to started and set start_time to now."""
        self.status = RunStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status of the process to finished and set end_time to now."""
        self.status = RunStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self) -> None:
        """Update the status of the process to error."""
        self.status = RunStatus.ERROR


class ProcessData(Base):
    __tablename__ = "process_data"
    """
    Base table to store the data of a generative process.
    """

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[str] = mapped_column(String, nullable=False)
    data_type: Mapped[str] = mapped_column(String, nullable=False)
    process_id: Mapped[int] = mapped_column(
        ForeignKey("generative_process.id", ondelete="CASCADE"),
        nullable=False,
    )
    is_input: Mapped[bool] = mapped_column(Boolean, default=True)

    process = relationship(
        "GenerativeProcess", foreign_keys=[process_id], overlaps="input,output"
    )


class GenerativeSession(Base):
    """
    Table to store all the information about a specific session of a generative model.

    A session belongs to the project it was created in, and its name is
    unique inside it. Sessions without a project predate projects; only
    administrators reach them.
    """

    __tablename__ = "generative_session"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "name", name="uq_generative_session_project_id_name"
        ),
        # SQLite treats every NULL as distinct, so the constraint above does not
        # stop two sessions without a project from sharing a name; this index does
        Index(
            "uq_generative_session_no_project_name",
            "name",
            unique=True,
            sqlite_where=text("project_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("project.id", ondelete="RESTRICT"), nullable=True
    )
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    # task name
    task_name: Mapped[str] = mapped_column(String, nullable=False)
    # model and parameters
    model_name: Mapped[str] = mapped_column(String)
    parameters: Mapped[JSON] = mapped_column(JSON)
    # metadata
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=True)
    # Huey id of the RAG indexing job most recently started for this session.
    # A pointer, never the truth: the job queue stays authoritative for whether
    # that job is still alive, so a stale id simply resolves to nothing.
    index_job_id: Mapped[str] = mapped_column(String, nullable=True)

    # Relationship with GenerativeSessionParameterHistory
    parameters_history: Mapped[List["GenerativeSessionParameterHistory"]] = (
        relationship(
            "GenerativeSessionParameterHistory",
            cascade="all, delete-orphan",
            back_populates="session",
        )
    )

    # Relationship with GenerativeProcess
    processes: Mapped[List["GenerativeProcess"]] = relationship(
        "GenerativeProcess", cascade="all, delete-orphan", back_populates="session"
    )

    # RAG documents belong to exactly one session. SQLite foreign keys are not
    # enforced here, so this ORM cascade -- not the ondelete on Document -- is
    # what deletes them when the session goes away.
    documents: Mapped[List["Document"]] = relationship(
        "Document", back_populates="session", cascade="all, delete-orphan"
    )


class Pipeline(Base):
    __tablename__ = "pipeline"
    """
    Table to store all the information about a pipeline.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    steps: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    edges: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    # Dead columns, kept for compatibility. Results live in NodeArtifact now,
    # keyed by a PROVIDES key rather than by node type. They are still read by
    # the pipelines endpoints (dataexploration/results, filter_models) and by
    # the results view in the front, so dropping them is a change to those.
    exploration: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=True)
    train: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=True)
    prediction: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=True)

    pipeline_runs: Mapped[List["PipelineRun"]] = relationship(
        "PipelineRun", cascade="all, delete-orphan", back_populates="pipeline"
    )


class PipelineRun(Base):
    __tablename__ = "pipeline_run"
    """
    Table to store one execution of a pipeline.

    The definition of a graph lives in ``Pipeline`` and changes as the user
    edits it; a run freezes the ``steps`` and ``edges`` it actually executed,
    so a past execution stays readable after the pipeline it came from was
    rewritten.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    pipeline_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline.id", ondelete="CASCADE"), nullable=False
    )
    steps: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    edges: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )
    delivery_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    start_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    status: Mapped[Enum] = mapped_column(
        Enum(PipelineRunStatus),
        nullable=False,
        default=PipelineRunStatus.NOT_STARTED,
    )
    error_message: Mapped[str] = mapped_column(String, nullable=True)

    pipeline: Mapped["Pipeline"] = relationship(
        "Pipeline", back_populates="pipeline_runs"
    )
    node_runs: Mapped[List["NodeRun"]] = relationship(
        "NodeRun", cascade="all, delete-orphan", back_populates="pipeline_run"
    )

    def set_status_as_delivered(self) -> None:
        """Update the status of the pipeline run to delivered."""
        self.status = PipelineRunStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status of the pipeline run to started."""
        self.status = PipelineRunStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status of the pipeline run to finished."""
        self.status = PipelineRunStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self, error_message: Optional[str] = None) -> None:
        """Update the status of the pipeline run to error."""
        self.status = PipelineRunStatus.ERROR
        self.error_message = error_message
        self.end_time = datetime.now()


class NodeRun(Base):
    __tablename__ = "pipeline_node_run"
    """
    Table to store the execution of one node of a pipeline run.

    A node is one unit. ``block_id`` is the visual block the node belongs to:
    an editor groups several units into one block on the canvas, so a block
    maps to N node runs and its status is an aggregate of theirs. In the first
    version every block holds exactly one unit and ``block_id`` equals
    ``node_id``, but the column is here from the start so growing to N never
    needs a migration.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    pipeline_run_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline_run.id", ondelete="CASCADE"), nullable=False
    )
    node_id: Mapped[str] = mapped_column(String, nullable=False)
    block_id: Mapped[str] = mapped_column(String, nullable=False)
    #: Class name of the unit this node runs, as the component registry knows it.
    node_type: Mapped[str] = mapped_column(String, nullable=False)
    config: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=True)
    input: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=True)
    output: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )
    delivery_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    start_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    status: Mapped[Enum] = mapped_column(
        Enum(NodeRunStatus),
        nullable=False,
        default=NodeRunStatus.NOT_STARTED,
    )
    error_message: Mapped[str] = mapped_column(String, nullable=True)

    pipeline_run: Mapped["PipelineRun"] = relationship(
        "PipelineRun", back_populates="node_runs"
    )
    artifacts: Mapped[List["NodeArtifact"]] = relationship(
        "NodeArtifact", cascade="all, delete-orphan", back_populates="node_run"
    )

    def set_status_as_delivered(self) -> None:
        """Update the status of the node run to delivered."""
        self.status = NodeRunStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status of the node run to started."""
        self.status = NodeRunStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status of the node run to finished."""
        self.status = NodeRunStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self, error_message: Optional[str] = None) -> None:
        """Update the status of the node run to error."""
        self.status = NodeRunStatus.ERROR
        self.error_message = error_message
        self.end_time = datetime.now()

    def set_status_as_cancelled(self) -> None:
        """Update the status of the node run to cancelled.

        A node that never ran because an earlier one failed, as opposed to one
        still waiting its turn.
        """
        self.status = NodeRunStatus.CANCELLED
        self.end_time = datetime.now()


class NodeArtifact(Base):
    __tablename__ = "pipeline_node_artifact"
    """
    Table to store one output of a node run.

    ``key`` is a key from the unit's ``PROVIDES``, so what a node emits is
    named by its own declared contract rather than by a column per node type.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    node_run_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline_node_run.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)

    node_run: Mapped["NodeRun"] = relationship("NodeRun", back_populates="artifacts")


class Converter(Base):
    __tablename__ = "converter"
    """
    Table to store a list of converters applied to a dataset.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    notebook_id: Mapped[int] = mapped_column(
        ForeignKey("notebook.id", ondelete="CASCADE")
    )
    huey_id: Mapped[str] = mapped_column(String, nullable=True)
    converter: Mapped[str] = mapped_column(String, nullable=False)
    parameters: Mapped[JSON] = mapped_column(JSON)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    status: Mapped[Enum] = mapped_column(
        Enum(ConverterStatus),
        nullable=False,
        default=ConverterStatus.NOT_STARTED,
    )
    delivery_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    start_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)

    # Relationships
    notebook: Mapped["Notebook"] = relationship(back_populates="converters")

    def set_status_as_delivered(self) -> None:
        """Update the status of the list to delivered and set delivery_time
        to now.
        """
        self.status = ConverterStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status of the list to started and set start_time
        to now.
        """
        self.status = ConverterStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status of the list to finished and set end_time
        to now.
        """
        self.status = ConverterStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self) -> None:
        """Update the status of the list to error."""
        self.status = ConverterStatus.ERROR


class Notebook(Base):
    """
    Table to store all the information about a notebook.

    A notebook belongs to the project it was created in. Notebooks without a
    project predate projects and were built on universal datasets; only
    administrators reach them.
    """

    __tablename__ = "notebook"

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("dataset.id", ondelete="CASCADE")
    )
    project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("project.id", ondelete="RESTRICT"), nullable=True
    )
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=True)
    description: Mapped[str] = mapped_column(String, nullable=True)
    # Relationships
    explorers: Mapped[List["Explorer"]] = relationship(
        back_populates="notebook", cascade="all, delete-orphan"
    )
    converters: Mapped[List["Converter"]] = relationship(
        back_populates="notebook", cascade="all, delete-orphan"
    )
    dataset: Mapped["Dataset"] = relationship(back_populates="notebooks")


class GenerativeSessionParameterHistory(Base):
    __tablename__ = "parameter_history"
    """
    Table to store the parameters of a generative session and their
    modification history.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("generative_session.id", ondelete="CASCADE"),
        nullable=False,
    )
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=False)
    # Model active when this snapshot was taken. Nullable so pre-migration rows
    # remain valid; the parameters-history derivation only emits a model-change
    # event when two consecutive snapshots both carry a model name that differs.
    model_name: Mapped[str] = mapped_column(String, nullable=True)
    modified_at: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
    )

    # Relationship with GenerativeSession
    session = relationship(
        "GenerativeSession",
        back_populates="parameters_history",
        cascade="all, delete",
    )


class Explorer(Base):
    __tablename__ = "explorer"
    """
    Table to store all the information about a explorer.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    notebook_id: Mapped[int] = mapped_column(
        ForeignKey("notebook.id", ondelete="CASCADE")
    )
    huey_id: Mapped[str] = mapped_column(String, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
    # explorer
    columns: Mapped[JSON] = mapped_column(JSON, nullable=False)
    exploration_type: Mapped[str] = mapped_column(String, nullable=False)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=False)
    exploration_path: Mapped[str] = mapped_column(String, nullable=True)
    # Render artifacts built once, when the exploration is created, so results
    # keep rendering after the explorer class is removed from the registry.
    artifacts_path: Mapped[str] = mapped_column(String, nullable=True)
    # Per artifact index -> edited plotly figure, applied over the stored
    # artifacts on read. Kept apart from artifacts_path so the computed figure
    # survives an edit and a reset can restore it.
    plot_overrides: Mapped[JSON] = mapped_column(JSON, nullable=True)
    # Metadata
    name: Mapped[str] = mapped_column(String, nullable=True)

    delivery_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    start_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    status: Mapped[Enum] = mapped_column(
        Enum(ExplorerStatus), nullable=False, default=ExplorerStatus.NOT_STARTED
    )
    # Relationships
    notebook: Mapped["Notebook"] = relationship(back_populates="explorers")

    def set_status_as_delivered(self) -> None:
        """Update the status to delivered and set delivery_time to now."""
        self.status = ExplorerStatus.DELIVERED
        self.delivery_time = datetime.now()

    def set_status_as_started(self) -> None:
        """Update the status to started and set start_time to now."""
        self.status = ExplorerStatus.STARTED
        self.start_time = datetime.now()

    def set_status_as_finished(self) -> None:
        """Update the status to finished and set end_time to now."""
        self.status = ExplorerStatus.FINISHED
        self.end_time = datetime.now()

    def set_status_as_error(self) -> None:
        """Update the status to error."""
        self.status = ExplorerStatus.ERROR

    def delete_result(self) -> None:
        """Delete the result of the explorer."""
        from DashAI.back.exploration.artifact_store import delete_artifacts

        delete_artifacts(self.artifacts_path)
        self.artifacts_path = None

        if self.exploration_path is not None:
            path = pathlib.Path(self.exploration_path)
            if path.exists():
                if path.is_dir():
                    if len(list(path.iterdir())) == 0:
                        path.rmdir()
                    else:
                        raise FileExistsError(
                            f"Error deleting the exploration result, "
                            f"directory {path} is not empty."
                        )
                else:
                    path.unlink()

            self.exploration_path = None
            self.status = ExplorerStatus.NOT_STARTED
            self.delivery_time = None
            self.start_time = None
            self.end_time = None


"""
RAG tables
"""


class RAGExtractor(Base):
    __tablename__ = "rag_extractor"
    """
    Canonical extractor configuration shared across documents.

    Stores a component_name + params pair. Multiple documents can reference
    the same extractor config via extractor_id FK.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    component_name: Mapped[str] = mapped_column(String, nullable=False)
    params: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    # Relationship back to documents using this extractor
    documents: Mapped[List["Document"]] = relationship(
        "Document", back_populates="extractor_record"
    )


class ProcessedDocumentContent(Base):
    __tablename__ = "processed_document_content"
    """
    Cache of extracted document text, one row per document (1:1).

    The signature captures the file content hash and the extractor
    configuration used. It is kept for tracking purposes but no longer
    participates in uniqueness: re-extraction overwrites the single row.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("document.id", ondelete="CASCADE"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    signature: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)

    document: Mapped["Document"] = relationship(
        "Document", back_populates="processed_contents"
    )

    __table_args__ = (
        UniqueConstraint("document_id", name="uq_processed_document_content_document"),
    )


class Document(Base):
    __tablename__ = "document"
    """
    Table to store all the information about a document.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("generative_session.id", ondelete="CASCADE"), nullable=False
    )
    file_name: Mapped[str] = mapped_column(String, nullable=False)
    file_type: Mapped[str] = mapped_column(String, nullable=False)
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    # Unique per session, not globally: the same file uploaded into two
    # sessions is two documents, each with its own extractor choice.
    file_hash: Mapped[str] = mapped_column(String, nullable=False)
    optional_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=True)
    extractor_id: Mapped[int] = mapped_column(
        ForeignKey("rag_extractor.id", ondelete="RESTRICT"), nullable=False
    )
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )

    session: Mapped["GenerativeSession"] = relationship(
        "GenerativeSession", back_populates="documents"
    )

    chunks: Mapped[List["Chunk"]] = relationship(
        "Chunk",
        back_populates="document",
        cascade="all, delete-orphan",
    )

    embedding_matrices: Mapped[List["RAGEmbeddingMatrix"]] = relationship(
        "RAGEmbeddingMatrix", back_populates="document", cascade="all, delete-orphan"
    )

    extractor_record: Mapped[Optional["RAGExtractor"]] = relationship(
        "RAGExtractor", back_populates="documents"
    )

    processed_contents: Mapped[List["ProcessedDocumentContent"]] = relationship(
        "ProcessedDocumentContent",
        back_populates="document",
        cascade="all, delete-orphan",
    )

    # SQLite foreign keys are not enforced (no PRAGMA foreign_keys=ON), so the
    # ondelete=CASCADE above is documentation only: this cascade is what
    # actually removes the membership rows when a document is deleted.
    chunk_set_links: Mapped[List["RAGChunkSetDocument"]] = relationship(
        "RAGChunkSetDocument",
        back_populates="document",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint(
            "session_id", "file_hash", name="uq_document_session_file_hash"
        ),
    )

    def get_embedding_matrix(
        self, chunk_set_id: int, embedding_model_id: int
    ) -> Optional["RAGEmbeddingMatrix"]:
        for matrix in self.embedding_matrices:
            if (
                matrix.chunk_set_id == chunk_set_id
                and matrix.embedding_model_id == embedding_model_id
            ):
                return matrix
        return None


class Chunk(Base):
    __tablename__ = "chunk"
    """
    Table to store all the information about a chunk.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    chunk_set_id: Mapped[int] = mapped_column(
        ForeignKey("rag_chunk_set.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("document.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_metadata: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSON, nullable=True
    )

    document: Mapped["Document"] = relationship("Document", back_populates="chunks")
    chunk_set: Mapped["RAGChunkSet"] = relationship(
        "RAGChunkSet", back_populates="chunks"
    )

    __table_args__ = (
        UniqueConstraint(
            "chunk_set_id",
            "document_id",
            "chunk_index",
            name="uix_chunk_set_doc_index",
        ),
    )


class RAGChunkSet(Base):
    __tablename__ = "rag_chunk_set"
    """
    Canonical identity for a set of chunks produced by a processing pipeline.
    Two sessions with the same documents + same pipeline config share the same
    chunk set (same signature → same row).
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    signature: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    parameters: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    chunks: Mapped[List["Chunk"]] = relationship(
        "Chunk",
        back_populates="chunk_set",
        cascade="all, delete-orphan",
    )
    documents: Mapped[List["RAGChunkSetDocument"]] = relationship(
        "RAGChunkSetDocument",
        back_populates="chunk_set",
        cascade="all, delete-orphan",
    )
    embedding_matrices: Mapped[List["RAGEmbeddingMatrix"]] = relationship(
        "RAGEmbeddingMatrix",
        back_populates="chunk_set",
    )
    retriever_links: Mapped[List["RAGRetrieverChunkSet"]] = relationship(
        "RAGRetrieverChunkSet",
        back_populates="chunk_set",
        cascade="all, delete-orphan",
    )


class RAGChunkSetDocument(Base):
    __tablename__ = "rag_chunk_set_document"
    """Which documents belong to a chunk set."""
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    chunk_set_id: Mapped[int] = mapped_column(
        ForeignKey("rag_chunk_set.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("document.id", ondelete="CASCADE"), nullable=False
    )

    chunk_set: Mapped["RAGChunkSet"] = relationship(
        "RAGChunkSet",
        back_populates="documents",
    )
    document: Mapped["Document"] = relationship(
        "Document", back_populates="chunk_set_links"
    )

    __table_args__ = (
        UniqueConstraint(
            "chunk_set_id",
            "document_id",
            name="uix_chunk_set_document",
        ),
    )


class RAGRetrieverChunkSet(Base):
    __tablename__ = "rag_retriever_chunk_set"
    """Links a retriever to the chunk set it operates on."""
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    retriever_id: Mapped[int] = mapped_column(
        ForeignKey("rag_retriever.id", ondelete="CASCADE"), nullable=False
    )
    chunk_set_id: Mapped[int] = mapped_column(
        ForeignKey("rag_chunk_set.id", ondelete="CASCADE"), nullable=False
    )

    chunk_set: Mapped["RAGChunkSet"] = relationship(
        "RAGChunkSet",
        back_populates="retriever_links",
    )

    __table_args__ = (
        UniqueConstraint(
            "retriever_id",
            "chunk_set_id",
            name="uix_retriever_chunk_set",
        ),
    )


class RAGPrompt(Base):
    __tablename__ = "rag_prompt"
    """
    Table to store all the information about a RAG prompt.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    class_name: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=True)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=True)
    parameters_hash: Mapped[str] = mapped_column(String, nullable=False)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )

    # No cascade: rows here are deduplicated by parameters_hash, so one row is
    # shared by every session that landed on the same template. Cascading would
    # delete *other* sessions' pipelines along with the prompt.
    pipelines: Mapped[List["RAGPipeline"]] = relationship(
        "RAGPipeline", back_populates="prompt", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("parameters_hash", name="uq_rag_prompt_params_hash"),
    )


class RAGGenerationModel(Base):
    __tablename__ = "rag_generation_model"
    """
    Table to store all the information about a generation model.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    class_name: Mapped[str] = mapped_column(String, nullable=False)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=True)
    parameters_hash: Mapped[str] = mapped_column(String, nullable=False)

    # Relationships
    pipelines: Mapped[List["RAGPipeline"]] = relationship(
        back_populates="generation_model"
    )

    __table_args__ = (
        UniqueConstraint("parameters_hash", name="uq_rag_gen_model_params_hash"),
    )


class RAGPipeline(Base):
    __tablename__ = "rag_pipeline"
    """
    Table to store all the information about a RAG pipeline.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("generative_session.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=True)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=True)

    chunking_model_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("rag_chunking_model.id", ondelete="CASCADE"), nullable=True
    )
    prompt_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("rag_prompt.id", ondelete="CASCADE"), nullable=True
    )
    generation_model_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("rag_generation_model.id", ondelete="CASCADE"), nullable=True
    )

    # Relationships
    chunking_model: Mapped["RAGChunkingModel"] = relationship(
        "RAGChunkingModel", back_populates="pipelines"
    )
    retriever: Mapped["RAGRetriever"] = relationship(
        "RAGRetriever",
        back_populates="pipeline",
        uselist=False,
    )
    prompt: Mapped["RAGPrompt"] = relationship("RAGPrompt", back_populates="pipelines")
    generation_model: Mapped["RAGGenerationModel"] = relationship(
        "RAGGenerationModel", back_populates="pipelines"
    )


class RAGChunkingModel(Base):
    __tablename__ = "rag_chunking_model"
    """
    Table to store all the information about a chunking model.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    class_name: Mapped[str] = mapped_column(String, nullable=False)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=True)

    pipelines: Mapped[List["RAGPipeline"]] = relationship(
        "RAGPipeline", back_populates="chunking_model"
    )

    __table_args__ = (
        UniqueConstraint(
            "class_name",
            "parameters",
            name="uix_rag_chunking_model_class_params",
        ),
    )


class RAGRetriever(Base):
    __tablename__ = "rag_retriever"
    """
    Canonical identity row for every retriever — unit (sparse/dense) or composite.

    Sub-tables (RAGSparseRetriever, RAGDenseRetriever) reference this row
    via bridge_id. Composite children are stored in rag_retriever_child.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    class_name: Mapped[str] = mapped_column(String, nullable=False)
    pipeline_id: Mapped[int] = mapped_column(
        ForeignKey("rag_pipeline.id", ondelete="CASCADE"), nullable=False
    )

    pipeline: Mapped["RAGPipeline"] = relationship(back_populates="retriever")
    children: Mapped[List["RAGRetrieverChild"]] = relationship(
        "RAGRetrieverChild",
        foreign_keys="RAGRetrieverChild.parent_id",
        back_populates="parent",
        cascade="all, delete-orphan",
    )
    sparse_detail: Mapped[Optional["RAGSparseRetriever"]] = relationship(
        "RAGSparseRetriever",
        back_populates="bridge",
        uselist=False,
    )
    dense_detail: Mapped[Optional["RAGDenseRetriever"]] = relationship(
        "RAGDenseRetriever",
        back_populates="bridge",
        uselist=False,
    )


class RAGRetrieverChild(Base):
    __tablename__ = "rag_retriever_child"
    """
    Link table for composite retrievers: maps a parent composite to its
    ordered child retrievers. Both parent and child reference rag_retriever.id.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    parent_id: Mapped[int] = mapped_column(
        ForeignKey("rag_retriever.id", ondelete="CASCADE"),
        nullable=False,
    )
    child_id: Mapped[int] = mapped_column(
        ForeignKey("rag_retriever.id", ondelete="CASCADE"),
        nullable=False,
    )
    child_order: Mapped[int] = mapped_column(Integer, nullable=False)

    parent: Mapped["RAGRetriever"] = relationship(
        "RAGRetriever",
        foreign_keys=[parent_id],
        back_populates="children",
    )

    __table_args__ = (
        UniqueConstraint(
            "parent_id",
            "child_order",
            name="uix_retriever_child_order",
        ),
    )


class RAGSparseRetriever(Base):
    __tablename__ = "rag_sparse_retriever"
    """
    Table to store all the information about a sparse retriever.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    bridge_id: Mapped[int] = mapped_column(
        ForeignKey("rag_retriever.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_set_id: Mapped[int] = mapped_column(
        ForeignKey("rag_chunk_set.id", ondelete="CASCADE"),
        nullable=False,
    )
    class_name: Mapped[str] = mapped_column(String, nullable=False)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=True)
    storage_folder: Mapped[str] = mapped_column(String, nullable=False)

    bridge: Mapped["RAGRetriever"] = relationship(
        "RAGRetriever",
        back_populates="sparse_detail",
    )
    chunk_set: Mapped["RAGChunkSet"] = relationship("RAGChunkSet")

    __table_args__ = (
        UniqueConstraint(
            "class_name",
            "parameters",
            "chunk_set_id",
            name="uix_rag_sparse_retriever",
        ),
    )


class RAGDenseRetriever(Base):
    __tablename__ = "rag_dense_retriever"
    """
    Table to store all the information about a dense retriever.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    bridge_id: Mapped[int] = mapped_column(
        ForeignKey("rag_retriever.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_set_id: Mapped[int] = mapped_column(
        ForeignKey("rag_chunk_set.id", ondelete="CASCADE"),
        nullable=False,
    )
    class_name: Mapped[str] = mapped_column(String, nullable=False)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=True)
    embedding_model_id: Mapped[int] = mapped_column(
        ForeignKey("rag_embedding_model.id", ondelete="CASCADE"), nullable=False
    )
    bridge: Mapped["RAGRetriever"] = relationship(
        "RAGRetriever",
        back_populates="dense_detail",
    )
    chunk_set: Mapped["RAGChunkSet"] = relationship("RAGChunkSet")
    embedding_model: Mapped["RAGEmbeddingModel"] = relationship(
        "RAGEmbeddingModel", back_populates="dense_retrievers"
    )

    __table_args__ = (
        UniqueConstraint(
            "class_name",
            "parameters",
            "chunk_set_id",
            "embedding_model_id",
            name="uix_rag_dense_retriever",
        ),
    )


class RAGEmbeddingModel(Base):
    __tablename__ = "rag_embedding_model"
    """
    Table to store embedding model configurations.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    class_name: Mapped[str] = mapped_column(String, nullable=False)
    parameters: Mapped[JSON] = mapped_column(JSON, nullable=True)

    # Relationships
    embedding_matrices: Mapped[List["RAGEmbeddingMatrix"]] = relationship(
        back_populates="embedding_model", cascade="all, delete-orphan"
    )
    dense_retrievers: Mapped[List["RAGDenseRetriever"]] = relationship(
        back_populates="embedding_model"
    )

    __table_args__ = (
        UniqueConstraint(
            "class_name",
            "parameters",
            name="uix_rag_embedding_model_class_params",
        ),
    )


class RAGEmbeddingMatrix(Base):
    __tablename__ = "rag_embedding_matrix"
    """
    Table to store embedding matrices for each unique combination of
    document, chunk set, and embedding model.
    """
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("document.id", ondelete="CASCADE"), nullable=False
    )
    chunk_set_id: Mapped[int] = mapped_column(
        ForeignKey("rag_chunk_set.id", ondelete="CASCADE"), nullable=False
    )
    embedding_model_id: Mapped[int] = mapped_column(
        ForeignKey("rag_embedding_model.id", ondelete="CASCADE"), nullable=False
    )
    storage_folder: Mapped[str] = mapped_column(String, nullable=False)
    matrix_shape: Mapped[List[int]] = mapped_column(JSON, nullable=False)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )

    document: Mapped["Document"] = relationship(
        "Document", back_populates="embedding_matrices"
    )
    chunk_set: Mapped["RAGChunkSet"] = relationship(
        "RAGChunkSet",
        back_populates="embedding_matrices",
    )
    embedding_model: Mapped["RAGEmbeddingModel"] = relationship(
        "RAGEmbeddingModel", back_populates="embedding_matrices"
    )

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "chunk_set_id",
            "embedding_model_id",
            name="uix_document_chunk_set_embedding",
        ),
    )

    @property
    def num_chunks(self) -> int:
        """Return the number of chunks in this embedding matrix."""
        return self.matrix_shape[0] if self.matrix_shape else 0

    @property
    def embedding_dimension(self) -> int:
        """Return the embedding dimension."""
        return self.matrix_shape[1] if len(self.matrix_shape) > 1 else 0

    @classmethod
    def get_by_tuple(
        cls, session, document_id: int, chunk_set_id: int, embedding_model_id: int
    ) -> Optional["RAGEmbeddingMatrix"]:
        return (
            session.query(cls)
            .filter(
                cls.document_id == document_id,
                cls.chunk_set_id == chunk_set_id,
                cls.embedding_model_id == embedding_model_id,
            )
            .first()
        )


class Datafile(Base):
    """A download of a dataset source, cached for importing it as datasets.

    A datafile belongs to the user who downloaded it, since the download used
    that user's credential and may hold private or gated data: only that user
    and the administrators see and use it. Each user downloads a dataset once.
    Datafiles that predate users have no owner and only administrators see them.
    """

    __tablename__ = "datafile"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("user.id", ondelete="SET NULL"), nullable=True
    )
    source_name: Mapped[str] = mapped_column(String, nullable=False)
    dataset_id: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    local_path: Mapped[str] = mapped_column(String, nullable=True)
    status: Mapped[Enum] = mapped_column(
        Enum(DatafileStatus),
        nullable=False,
        default=DatafileStatus.DOWNLOADING,
    )
    error_message: Mapped[str] = mapped_column(String, nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )

    __table_args__ = (
        UniqueConstraint(
            "created_by_id",
            "source_name",
            "dataset_id",
            name="uq_datafile_created_by_id_source_dataset",
        ),
    )


class StatisticalTest(Base):
    __tablename__ = "statistical_test"
    """
    A saved statistical test result.
    """

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    # Shared by every row of a per-run batch (e.g. a Shapiro fan-out) so they
    # can be listed together. its null for single row results
    group_id: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    model_session_id: Mapped[int] = mapped_column(
        ForeignKey("model_session.id", ondelete="CASCADE")
    )

    # optional name and description when test is saved by the user
    name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # What was tested
    test_name: Mapped[str] = mapped_column(String, nullable=False)
    metric_name: Mapped[str] = mapped_column(String, nullable=False)
    metric_split: Mapped[str] = mapped_column(String, nullable=False)
    alpha: Mapped[float] = mapped_column(Float, nullable=False)

    # Participating runs + a name map
    run_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    run_names: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Extra test-specific input params (e.g. {"alternative": "two-sided"})
    params: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Outcome. statistic / p_value nullable: not every test reports them.
    statistic: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    significant: Mapped[bool] = mapped_column(Boolean, nullable=False)
    interpretation: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Free-form JSON payloads keep the table test-agnostic.
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    posthoc: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    created: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Credential(Base):
    __tablename__ = "credential"
    """
    Table to store encrypted credentials for external platforms.

    Each credential belongs to one user: a user stores a platform key once and
    only that user's requests and jobs use it, in any of their projects.
    """
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_credential_user_id_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    encrypted_key: Mapped[str] = mapped_column(Text, nullable=False)
    verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    created: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    last_modified: Mapped[DateTime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )
