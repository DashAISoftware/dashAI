from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class FolderCreateParams(BaseModel):
    name: str


class FolderUpdateParams(BaseModel):
    name: str


class Folder(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    # None for universal folders, which only administrators change
    project_id: Optional[int] = None
    name: str
    created: datetime
    last_modified: datetime
