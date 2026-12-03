from typing import Dict, Optional, Union

from pydantic import BaseModel


class RunParams(BaseModel):
    """The run a client creates.

    The files of a run (the trained model and the optimization plots) are
    written by the server when the run is trained, so their paths are not
    accepted here; a client that sends them has them ignored.
    """

    model_session_id: int
    model_name: str
    name: str
    parameters: dict
    optimizer_name: str
    optimizer_parameters: dict
    goal_metric: str
    description: Union[str, None] = None
    nested: Optional[dict] = None


class UpdateRunParams(BaseModel):
    run_name: Optional[str] = None
    run_description: Optional[str] = None
    parameters: Optional[Dict] = None
    optimizer: Optional[str] = None
    optimizer_parameters: Optional[Dict] = None
    goal_metric: Optional[str] = None
    nested: Optional[dict] = None
