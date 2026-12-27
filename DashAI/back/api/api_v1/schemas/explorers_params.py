from typing import Any, Dict, List, Union

from pydantic import BaseModel

from DashAI.back.api.api_v1.schemas.server_time import ServerDatetime
from DashAI.back.core.enums.status import ExplorerStatus


class ExplorerBase(BaseModel):
    columns: List[Dict[str, Any]]
    parameters: Dict[str, Any]
    name: Union[str, None] = None


class ExplorerCreate(ExplorerBase):
    notebook_id: int
    exploration_type: str


class Explorer(ExplorerBase):
    id: int
    notebook_id: int
    exploration_type: str
    created: ServerDatetime
    last_modified: ServerDatetime

    delivery_time: Union[ServerDatetime, None] = None
    start_time: Union[ServerDatetime, None] = None
    end_time: Union[ServerDatetime, None] = None
    exploration_path: Union[str, None] = None
    status: ExplorerStatus


class ExplorerResultsOptions(BaseModel):
    options: Union[Dict[str, Any], None] = None
