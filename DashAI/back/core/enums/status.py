from enum import Enum


class ExplainerStatus(Enum):
    NOT_STARTED = 0
    DELIVERED = 1
    STARTED = 2
    FINISHED = 3
    ERROR = 4
    CANCELLED = 5


class ReportStatus(Enum):
    NOT_STARTED = 0
    DELIVERED = 1
    STARTED = 2
    FINISHED = 3
    ERROR = 4
    CANCELLED = 5


class RunStatus(Enum):
    NOT_STARTED = 0
    DELIVERED = 1
    STARTED = 2
    FINISHED = 3
    ERROR = 4
    CANCELLED = 5


class ExplorerStatus(Enum):
    NOT_STARTED = 0
    DELIVERED = 1
    STARTED = 2
    FINISHED = 3
    ERROR = 4
    CANCELLED = 5


class ConverterStatus(Enum):
    NOT_STARTED = 0
    DELIVERED = 1
    STARTED = 2
    FINISHED = 3
    ERROR = 4
    CANCELLED = 5


class PluginStatus(Enum):
    REGISTERED = 1
    INSTALLED = 2
    ERROR = 99


class DatasetStatus(Enum):
    NOT_STARTED = 0
    DELIVERED = 1
    STARTED = 2
    FINISHED = 3
    ERROR = 4
    CANCELLED = 5


class DocumentStatus(Enum):
    NOT_STARTED = 0
    DELIVERED = 1
    STARTED = 2
    FINISHED = 3
    ERROR = 4
    CANCELLED = 5


class PredictionStatus(Enum):
    NOT_STARTED = 0
    DELIVERED = 1
    STARTED = 2
    FINISHED = 3
    ERROR = 4
    CANCELLED = 5


class DatafileStatus(Enum):
    DOWNLOADING = "downloading"
    READY = "ready"
    ERROR = "error"
    CANCELLED = "cancelled"
