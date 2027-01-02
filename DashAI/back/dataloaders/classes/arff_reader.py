"""Reader of ARFF files on top of liac-arff.

liac-arff parses the values, sparse rows included, but it is strict about the
header, knows no dates and cuts unquoted values at the first space. Many files
are looser than that, so every line is brought to the form it accepts before
it is parsed.

Sparse files leave zeros out, so a small one can hide far more columns than a
dataset can be stored, previewed or summarized with in a sensible time. Those
past ``MAX_SPARSE_COLUMNS`` are refused with a message.
"""

import re
from dataclasses import dataclass
from itertools import islice
from typing import TYPE_CHECKING, Iterator, List, Optional, Set, TextIO, Tuple

if TYPE_CHECKING:
    import pandas as pd

MAX_SPARSE_COLUMNS = 5000

_ATTRIBUTE = re.compile(
    r"@attribute\s+('(?:\\.|[^\\])*?'(?=\s)|\"(?:\\.|[^\\])*?\"(?=\s)|\S+)\s+(.+)$",
    re.IGNORECASE,
)
_NOT_PLAIN = re.compile(r"[\s\"'{}]")
_INSTANCE_WEIGHT = re.compile(r"\{\s*[\d.]+\s*\}")
_VALUE = {
    separator: re.compile(
        rf"\s*(?:('(?:\\.|''|[^'\\])*'|\"(?:\\.|\"\"|[^\"\\])*\")\s*(?={separator}|$)"
        rf"|([^{separator}]*))"
    )
    for separator in (",", "\t")
}
_ESCAPES = {
    quote: re.compile(rf"\\(?:[\\\"'tnrbf%]|[0-3][0-7]{{2}}|u[0-9a-f]{{4}})|\\|{quote}")
    for quote in ("'", '"')
}
_DATE_PART = re.compile(r"'([^']*)'|(([A-Za-z])\3*)|([^A-Za-z']+)")
_ISO_DATE = "yyyy-MM-dd'T'HH:mm:ss"
_DATE_FIELDS = {
    "yyyy": "%Y",
    "yy": "%y",
    "MM": "%m",
    "dd": "%d",
    "HH": "%H",
    "mm": "%M",
    "ss": "%S",
}


@dataclass
class ArffAttribute:
    """A column as the header of the file declares it.

    Parameters
    ----------
    name : str
        Column name.
    kind : str
        ``"numeric"``, ``"nominal"``, ``"string"`` or ``"date"``.
    categories : list of str, optional
        Declared values, only for nominal attributes.
    date_format : str, optional
        strptime format, only for date attributes.
    """

    name: str
    kind: str
    categories: Optional[List[str]] = None
    date_format: Optional[str] = None


def read_arff(
    path: str, n_rows: Optional[int] = None
) -> Tuple["pd.DataFrame", List[ArffAttribute]]:
    """Read an ARFF file, dense or sparse.

    An unquoted ``?`` is a missing value in every attribute type; a quoted one
    is the text it says. A value that a sparse row leaves out is zero, or the
    first category of a nominal attribute. Dates stay as the text of the file.

    Parameters
    ----------
    path : str
        Path to the ARFF file.
    n_rows : int, optional
        Rows to read, all of them by default.

    Returns
    -------
    tuple of (pandas.DataFrame, list of ArffAttribute)
        The rows and the declared attributes, in the order of the file.

    Raises
    ------
    ValueError
        If the file is not valid ARFF, or is sparse and has more than
        ``MAX_SPARSE_COLUMNS`` columns. The message says what is wrong.
    """
    import arff

    with open(path, encoding=_detect_encoding(path)) as file:
        lines = _LiacLines(file)
        try:
            decoded = arff.ArffDecoder().decode(lines, return_type=arff.DENSE_GEN)
            rows = list(islice(decoded["data"], n_rows))
        except arff.ArffException as e:
            raise ValueError(_describe(e, lines.number)) from e
    attributes = lines.attributes
    for attribute, (_, declared) in zip(attributes, decoded["attributes"], strict=True):
        if attribute.kind == "nominal":
            attribute.categories = list(declared)
    return _to_frame(rows, attributes), attributes


def _describe(error: Exception, line: int) -> str:
    """Return what liac-arff says about a line, cut when it quotes a long row."""
    message = str(error.message).replace("%d", str(line), 1).replace("%%", "%")
    return f"{message[:200]}..." if len(message) > 200 else message


def _detect_encoding(path: str) -> str:
    """Return UTF-8 when the whole file is valid UTF-8, otherwise Latin 1."""
    import codecs

    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        with open(path, "rb") as file:
            while chunk := file.read(1 << 20):
                decoder.decode(chunk)
            decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return "latin-1"
    return "utf-8-sig"


class _LiacLines:
    """The lines of an ARFF file, each in the form liac-arff accepts.

    liac-arff only sees positional column names, so any name works. The real
    ones are in ``attributes``, which is complete once the data starts.
    ``number`` is the line of the file being read.
    """

    def __init__(self, file: TextIO) -> None:
        self.attributes: List[ArffAttribute] = []
        self.number = 0
        self._names: Set[str] = set()
        self._file = file

    def __iter__(self) -> Iterator[str]:
        yield "@RELATION data"
        in_data = False
        for line in self._file:
            self.number += 1
            text = line.strip()
            if not text or text.startswith("%"):
                continue
            if in_data:
                yield self._row(text)
            elif text.lower().startswith("@attribute"):
                yield self._attribute(text)
            elif text.lower().startswith("@data"):
                in_data = True
                yield "@DATA"

    def _attribute(self, text: str) -> str:
        """Register an attribute and return its declaration for liac-arff."""
        match = _ATTRIBUTE.match(text)
        if match is None:
            raise ValueError(f"Bad @ATTRIBUTE format, at line {self.number}.")
        name, declared = match.groups()
        if name[0] in "'\"" and name[-1] == name[0] and len(name) > 1:
            name = re.sub(r"\\(.)", r"\1", name[1:-1])
        if name in self._names:
            raise ValueError(
                f"The column name '{name}' is repeated, at line {self.number}."
            )

        self._names.add(name)
        attribute = ArffAttribute(name=name, kind="string")
        lowered = declared.lower()
        if declared.startswith("{"):
            tokens = _split(declared[1 : declared.rfind("}")], ",")
            values = [_quoted(token) for token in tokens if token not in ("", "?")]
            attribute.kind = "nominal"
            liac_type = "{" + ",".join(values) + "}"
        elif lowered.startswith(("numeric", "real", "int")):
            attribute.kind = "numeric"
            liac_type = "NUMERIC"
        elif lowered.startswith("date"):
            attribute.date_format = _strptime_format(declared[len("date") :])
            attribute.kind = "date" if attribute.date_format else "string"
            liac_type = "STRING"
        elif lowered.startswith("string"):
            liac_type = "STRING"
        else:
            raise ValueError(
                f"The type '{declared}' is not supported, at line {self.number}."
            )
        self.attributes.append(attribute)
        return f"@ATTRIBUTE a{len(self.attributes)} {liac_type}"

    def _row(self, text: str) -> str:
        """Return a data row for liac-arff, which reads sparse ones as they are."""
        n_columns = len(self.attributes)
        if not (text.startswith("{") and text.endswith("}")):
            return _dense_row(text, n_columns)
        if n_columns > MAX_SPARSE_COLUMNS:
            raise ValueError(
                f"This sparse file has {n_columns} columns and dashAI opens "
                f"sparse files of up to {MAX_SPARSE_COLUMNS} columns."
            )
        return text


def _dense_row(text: str, n_columns: int) -> str:
    """Return a data row separated by commas, with its loose values quoted.

    A last value left over, empty or the weight of the row, is dropped.
    """
    if not _NOT_PLAIN.search(text):
        extra = text.endswith(",") and text.count(",") == n_columns
        return text[:-1] if extra else text
    separator = "\t" if "\t" in text and "," not in text else ","
    values = _split(text, separator)
    if len(values) == n_columns + 1 and (
        not values[-1] or _INSTANCE_WEIGHT.fullmatch(values[-1])
    ):
        values.pop()
    return ",".join(
        _quoted(value) if _NOT_PLAIN.search(value) else value for value in values
    )


def _split(text: str, separator: str) -> List[str]:
    """Split a row by its separator, leaving quoted values alone."""
    values = []
    position = 0
    while True:
        match = _VALUE[separator].match(text, position)
        quoted, bare = match.groups()
        values.append(bare.strip() if quoted is None else quoted)
        position = match.end() + 1
        if position > len(text):
            return values


def _quoted(value: str) -> str:
    """Return a value between quotes, with the escapes liac-arff knows."""
    quote = value[0]
    if quote in "'\"" and len(value) > 1 and value[-1] == quote:
        body = value[1:-1].replace(quote * 2, f"\\{quote}")
    else:
        quote = '"'
        body = value.replace("\\", "\\\\")
    return quote + _ESCAPES[quote].sub(_escaped, body) + quote


def _escaped(match: "re.Match[str]") -> str:
    """Escape a lone backslash or quote and keep a known escape."""
    found = match.group()
    return found if len(found) > 1 else f"\\{found}"


def _strptime_format(declared: str) -> Optional[str]:
    """Translate the date format of a header, or None when it has no match."""
    pattern = declared.strip()
    if pattern[:1] in ("'", '"'):
        pattern = pattern[1:].rsplit(pattern[0], 1)[0]
    pattern = pattern or _ISO_DATE
    translated = []
    for match in _DATE_PART.finditer(pattern):
        literal, field, _, rest = match.groups()
        if field is None:
            translated.append((literal or rest or "").replace("%", "%%"))
        elif field in _DATE_FIELDS:
            translated.append(_DATE_FIELDS[field])
        elif field == "T":
            translated.append(field)
        else:
            return None
    return "".join(translated)


def _to_frame(rows: List[list], attributes: List[ArffAttribute]) -> "pd.DataFrame":
    """Build the DataFrame, numeric columns as float64 and the rest as text."""
    import pandas as pd

    columns = zip(*rows, strict=True) if rows else ([] for _ in attributes)
    return pd.DataFrame(
        {
            attribute.name: pd.Series(
                values, dtype="float64" if attribute.kind == "numeric" else object
            )
            for attribute, values in zip(attributes, columns, strict=True)
        }
    )
