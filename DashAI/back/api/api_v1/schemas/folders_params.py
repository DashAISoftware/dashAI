from pydantic import BaseModel, ConfigDict

from DashAI.back.api.api_v1.schemas.server_time import ServerDatetime


class FolderCreateParams(BaseModel):
    name: str


class FolderUpdateParams(BaseModel):
    name: str


class Folder(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created: ServerDatetime
    last_modified: ServerDatetime
