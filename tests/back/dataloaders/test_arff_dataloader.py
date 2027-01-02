"""ARFF DataLoader tests module."""

import pathlib
from typing import Any, Dict

import pytest
from sklearn.datasets import load_diabetes, load_iris, load_wine

from DashAI.back.dataloaders.classes.arff_dataloader import ARFFDataLoader
from tests.back.dataloaders.base_tabular_dataloader_tests import (
    BaseTabularDataLoaderTester,
)
from tests.back.test_datasets_generator import ARFFTestDatasetGenerator


@pytest.fixture(scope="module", autouse=True)
def _setup(test_datasets_path: pathlib.Path, random_state: int) -> None:
    """Generate the ARFF test datasets."""
    df_iris = load_iris(return_X_y=False, as_frame=True)["frame"]  # type: ignore
    df_wine = load_wine(return_X_y=False, as_frame=True)["frame"]  # type: ignore
    df_diabetes = load_diabetes(return_X_y=False, as_frame=True)["frame"]  # type: ignore

    for df, name in [(df_iris, "iris"), (df_wine, "wine"), (df_diabetes, "diabetes")]:
        ARFFTestDatasetGenerator(
            df=df,
            dataset_name=name,
            ouptut_path=test_datasets_path,
            random_state=random_state,
        )


class TestARFFDataloader(BaseTabularDataLoaderTester):
    @property
    def dataloader_cls(self):
        return ARFFDataLoader

    @property
    def data_type_name(self):
        return "arff"

    @pytest.mark.parametrize(
        ("dataset_path", "params", "nrows", "ncols"),
        [
            ("iris/basic.arff", {}, 150, 5),
            ("wine/basic.arff", {}, 178, 14),
            ("diabetes/basic.arff", {}, 442, 11),
        ],
        ids=[
            "test_load_arff_iris",
            "test_load_arff_wine",
            "test_load_arff_diabetes",
        ],
    )
    def test_load_data_from_file(
        self,
        test_datasets_path: pathlib.Path,
        dataset_path: str,
        params: Dict[str, Any],
        nrows: int,
        ncols: int,
    ) -> None:
        super()._test_load_data_from_file(
            dataset_path=test_datasets_path / self.data_type_name / dataset_path,
            params=params,
            nrows=nrows,
            ncols=ncols,
        )

    @pytest.mark.parametrize(
        (
            "dataset_path",
            "params",
            "train_nrows",
            "test_nrows",
            "val_nrows",
            "ncols",
        ),
        [
            ("iris/split.zip", {}, 50, 50, 50, 5),
            ("wine/split.zip", {}, 60, 60, 60, 14),
            ("diabetes/split.zip", {}, 148, 148, 148, 11),
        ],
        ids=[
            "test_load_arff_iris_from_split_zip",
            "test_load_arff_wine_from_split_zip",
            "test_load_arff_diabetes_from_split_zip",
        ],
    )
    def test_load_data_from_zip(
        self,
        test_datasets_path: pathlib.Path,
        dataset_path: str,
        params: Dict[str, Any],
        train_nrows: int,
        test_nrows: int,
        val_nrows: int,
        ncols: int,
    ):
        super()._test_load_data_from_zip(
            dataset_path=test_datasets_path / self.data_type_name / dataset_path,
            params=params,
            train_nrows=train_nrows,
            test_nrows=test_nrows,
            val_nrows=val_nrows,
            ncols=ncols,
        )

    @pytest.mark.parametrize(
        ("dataset_path", "params"),
        [
            ("iris/bad_format.arff", {}),
            ("wine/bad_format.arff", {}),
            ("diabetes/bad_format.arff", {}),
        ],
        ids=[
            "test_load_arff_iris_with_bad_format",
            "test_load_arff_wine_with_bad_format",
            "test_load_arff_diabetes_with_bad_format",
        ],
    )
    def test_dataloader_try_to_load_a_invalid_datasets(
        self,
        test_datasets_path: pathlib.Path,
        dataset_path: str,
        params: Dict[str, Any],
    ):
        super()._test_dataloader_try_to_load_a_invalid_datasets(
            dataset_path=test_datasets_path / self.data_type_name / dataset_path,
            params=params,
        )


# ---------------------------------------------------------------------------
# Native-type extraction tests
# ---------------------------------------------------------------------------


MIXED_ARFF = """@relation mixed

@attribute age NUMERIC
@attribute height REAL
@attribute count INTEGER
@attribute color {red, green, blue}

@data
25,1.75,3,red
30,1.80,5,green
22,1.60,1,blue
"""


def test_arff_supports_native_types_flag():
    """The ARFF loader declares it can expose native types."""
    assert ARFFDataLoader.SUPPORTS_NATIVE_TYPES is True
    assert ARFFDataLoader.get_metadata().get("supports_native_types") is True


def test_arff_extract_native_types_returns_full_schema(tmp_path: pathlib.Path):
    """All standard ARFF attribute kinds map to the expected DashAI types."""
    arff_path = tmp_path / "mixed.arff"
    arff_path.write_text(MIXED_ARFF)

    native_types = ARFFDataLoader().extract_native_types(str(arff_path), {})

    assert set(native_types.keys()) == {
        "age",
        "height",
        "count",
        "color",
    }

    # NUMERIC / REAL / INTEGER → Float / Float / Integer
    assert native_types["age"]["type"] == "Float"
    assert native_types["age"]["dtype"] == "float64"
    assert native_types["height"]["type"] == "Float"
    # scipy reports INTEGER as "numeric" but our mapping accepts both — assert
    # we get a numeric type (Float or Integer) without locking to scipy's quirk.
    assert native_types["count"]["type"] in {"Integer", "Float"}

    # NOMINAL → Categorical with categories from the header
    color = native_types["color"]
    assert color["type"] == "Categorical"
    assert color["encoder"] == "one_hot"
    assert sorted(color["categories"]) == ["blue", "green", "red"]

    # Each column carries an inference_reason that flags arff_metadata as source
    for col_info in native_types.values():
        assert col_info["inference_reason"]["source"] == "arff_metadata"


def test_arff_extract_native_types_shape_matches_ptype(tmp_path: pathlib.Path):
    """Native-type dict has the same keys DashAIPtype would produce."""
    from DashAI.back.types.inf.inference_methods import DashAIPtype

    arff_path = tmp_path / "mixed.arff"
    arff_path.write_text(MIXED_ARFF)

    native_types = ARFFDataLoader().extract_native_types(str(arff_path), {})
    arff_df = ARFFDataLoader()._read_arff_file(str(arff_path))
    ptype_types = DashAIPtype().infer_types(arff_df)

    # Both dicts cover the same columns
    assert set(native_types.keys()) == set(ptype_types.keys())

    # The minimal set of keys consumed downstream by transform_dataset_with_schema
    # is present in every column on both sides.
    required_keys = {"type", "dtype"}
    for col in native_types:
        assert required_keys.issubset(native_types[col].keys())
        assert required_keys.issubset(ptype_types[col].keys())

    # Categorical entries must carry categories + encoder on both sides.
    if native_types["color"]["type"] == "Categorical":
        assert "categories" in native_types["color"]
        assert "encoder" in native_types["color"]


def test_base_dataloader_default_extract_native_types_is_none():
    """Loaders that don't override return None — preserving today's path."""
    from DashAI.back.dataloaders.classes.csv_dataloader import CSVDataLoader

    assert CSVDataLoader.SUPPORTS_NATIVE_TYPES is False
    assert CSVDataLoader.get_metadata().get("supports_native_types") is False
    # extract_native_types may legitimately be called by callers that don't
    # gate on the flag; it must safely return None.
    assert CSVDataLoader().extract_native_types("/nonexistent", {}) is None


# ---------------------------------------------------------------------------
# Missing values, text, dates, quoting and sparse files
# ---------------------------------------------------------------------------


def _write(tmp_path: pathlib.Path, content: str, encoding: str = "utf-8") -> str:
    """Write an ARFF file and return its path."""
    path = tmp_path / "data.arff"
    path.write_bytes(content.encode(encoding))
    return str(path)


def _load(path: str, tmp_path: pathlib.Path):
    """Load an ARFF file the way an import does, with its native types."""
    from DashAI.back.dataloaders.classes.dashai_dataset import (
        transform_dataset_with_schema,
    )

    loader = ARFFDataLoader()
    dataset = loader.load_data(path, str(tmp_path / "work"), {})
    return transform_dataset_with_schema(dataset, loader.extract_native_types(path, {}))


def test_unquoted_question_mark_is_missing_in_every_attribute_type(
    tmp_path: pathlib.Path,
):
    """A bare ? is missing whatever the attribute type; a quoted one is a value."""
    path = _write(
        tmp_path,
        "@relation missing\n"
        "@attribute size numeric\n"
        "@attribute sex {MALE,FEMALE,'?'}\n"
        "@attribute note string\n"
        "@attribute day date 'yyyy-MM-dd'\n"
        "@data\n"
        "1.5,MALE,hello,'2020-01-31'\n"
        "?,?,?,?\n"
        "2.5,'?','?','2020-02-01'\n",
    )

    frame = ARFFDataLoader().load_preview(path, {})

    assert frame.isna().sum().to_dict() == {"size": 1, "sex": 1, "note": 1, "day": 1}
    assert frame["sex"].tolist() == ["MALE", None, "?"]
    assert frame["note"].tolist() == ["hello", None, "?"]

    dataset = _load(path, tmp_path)
    assert dataset.arrow_table.column("sex").null_count == 1
    assert sorted(dataset.types["sex"].categories) == ["?", "MALE"]


def test_text_attributes_load(tmp_path: pathlib.Path):
    """String attributes come in as text, with their commas and quotes."""
    path = _write(
        tmp_path,
        "@RELATION titanic\n"
        "@ATTRIBUTE name STRING\n"
        "@ATTRIBUTE survived {0,1}\n"
        "@DATA\n"
        "'Allen, Miss. Elisabeth',1\n"
        '"O\'Dwyer, Mrs. Edward",0\n'
        "'it\\'s here',1\n",
    )

    dataset = _load(path, tmp_path)

    assert dataset.to_pandas()["name"].tolist() == [
        "Allen, Miss. Elisabeth",
        "O'Dwyer, Mrs. Edward",
        "it's here",
    ]
    assert dataset.types["name"].to_string()["type"] == "Text"


def test_quoted_categories_load(tmp_path: pathlib.Path):
    """Categories quoted with either sign match their values in the data."""
    path = _write(
        tmp_path,
        "@RELATION diamonds\n"
        '@ATTRIBUTE cut {"Fair", "Very Good", "Ideal"}\n'
        "@ATTRIBUTE 'price in dollars' INTEGER\n"
        "@DATA\n"
        '"Very Good",326\n'
        "'Ideal',327\n"
        "Fair,328\n",
    )

    frame = ARFFDataLoader().load_preview(path, {})
    native_types = ARFFDataLoader().extract_native_types(path, {})

    assert frame["cut"].tolist() == ["Very Good", "Ideal", "Fair"]
    assert frame["price in dollars"].tolist() == [326.0, 327.0, 328.0]
    assert native_types["cut"]["categories"] == ["Fair", "Very Good", "Ideal"]


def test_sparse_files_load(tmp_path: pathlib.Path):
    """Omitted values are zero, or the first category of a nominal attribute."""
    path = _write(
        tmp_path,
        "@relation sparse\n"
        "@attribute a numeric\n"
        "@attribute b numeric\n"
        "@attribute class {no,yes}\n"
        "@data\n"
        "{0 1.5, 2 yes}\n"
        "{ }\n"
        "{1 ?,2 no}\n",
    )

    frame = ARFFDataLoader().load_preview(path, {})

    assert frame["a"].tolist() == [1.5, 0.0, 0.0]
    assert frame["b"].isna().tolist() == [False, False, True]
    assert frame["class"].tolist() == ["yes", "no", "no"]


@pytest.mark.parametrize(
    "content",
    [
        "@relation tabs\n@attribute\ta\tnumeric\n@attribute\tb\t{x,y}\n@data\n"
        "1\tx\n2\ty\n",
        "% no relation line\n@attribute a real [0, 9]\n@attribute b {x , y}\n@data\n"
        "% a comment\n\n 1 , x \n2,y\n",
        "@relation {odd name}\n@attribute a numeric\n@attribute b {x,y}\n@data\n"
        "1,x\r\n2,y",
    ],
    ids=["tab_separated", "loose_header", "odd_relation"],
)
def test_loose_files_keep_loading(tmp_path: pathlib.Path, content: str):
    """Files that are not strict ARFF but loaded before still load."""
    frame = ARFFDataLoader().load_preview(_write(tmp_path, content), {})

    assert frame["a"].tolist() == [1.0, 2.0]
    assert frame["b"].tolist() == ["x", "y"]


def test_values_with_spaces_and_no_quotes_are_kept_whole(tmp_path: pathlib.Path):
    """An unquoted value with spaces or an apostrophe is not cut short."""
    path = _write(
        tmp_path,
        "@relation loose\n"
        "@attribute city {New York, L'Aquila}\n"
        "@attribute note string\n"
        "@data\n"
        "New York,two words\n"
        "L'Aquila,'quoted, here'\n",
    )

    frame = ARFFDataLoader().load_preview(path, {})

    assert frame["city"].tolist() == ["New York", "L'Aquila"]
    assert frame["note"].tolist() == ["two words", "quoted, here"]


def test_latin_1_files_load(tmp_path: pathlib.Path):
    """A file that is not UTF-8 is read as Latin 1."""
    path = _write(
        tmp_path,
        "@relation l\n@attribute c {café,té}\n@data\ncafé\nté\n",
        encoding="latin-1",
    )

    assert ARFFDataLoader().load_preview(path, {})["c"].tolist() == ["café", "té"]


def test_date_attributes_take_their_format_from_the_header(tmp_path: pathlib.Path):
    """Dates keep their text, typed with the format of the header or ISO 8601."""
    path = _write(
        tmp_path,
        "@relation dates\n"
        "@attribute day DATE 'dd/MM/yyyy'\n"
        "@attribute moment date\n"
        '@attribute hour date "HH:mm"\n'
        "@data\n"
        "'31/01/2020',2020-01-31T18:05:09,'18:05'\n"
        "?,?,?\n",
    )

    dataset = _load(path, tmp_path)

    assert dataset.to_pandas().iloc[0].tolist() == [
        "31/01/2020",
        "2020-01-31T18:05:09",
        "18:05",
    ]
    types = {name: kind.to_string() for name, kind in dataset.types.items()}
    assert (types["day"]["type"], types["day"]["format"]) == ("Date", "%d/%m/%Y")
    assert types["moment"]["type"] == "Timestamp"
    assert types["moment"]["format"] == "%Y-%m-%dT%H:%M:%S"
    assert (types["hour"]["type"], types["hour"]["format"]) == ("Time", "%H:%M")


def test_preview_reads_only_the_rows_it_shows(tmp_path: pathlib.Path):
    """The preview stops at n_rows."""
    path = _write(
        tmp_path, "@relation r\n@attribute a numeric\n@data\n" + "1\n" * 50 + "bad\n"
    )

    assert len(ARFFDataLoader().load_preview(path, {}, n_rows=20)) == 20


def test_the_error_names_the_line_that_cannot_be_read(tmp_path: pathlib.Path):
    """A file that does not match its header says where."""
    from datasets.builder import DatasetGenerationError

    path = _write(tmp_path, "@relation r\n@attribute color {red}\n@data\nred\npurple\n")

    with pytest.raises(DatasetGenerationError, match="purple.*line 5"):
        ARFFDataLoader().load_preview(path, {})


def test_a_sparse_file_too_wide_to_open_says_so(tmp_path: pathlib.Path):
    """A sparse file with too many columns is refused with its size."""
    from datasets.builder import DatasetGenerationError

    header = "".join(f"@attribute a{i} numeric\n" for i in range(5001))
    path = _write(tmp_path, f"@relation wide\n{header}@data\n{{0 1}}\n")

    with pytest.raises(DatasetGenerationError, match="5001 columns.*up to 5000"):
        ARFFDataLoader().load_preview(path, {})


def test_a_malformed_row_with_percent_signs_is_reported(tmp_path: pathlib.Path):
    """The error of a row with the wrong number of values names its line."""
    from datasets.builder import DatasetGenerationError

    path = _write(tmp_path, "@relation r\n@attribute a numeric\n@data\n1\n5%s,10%d,3\n")

    with pytest.raises(DatasetGenerationError, match="line 5"):
        ARFFDataLoader().load_preview(path, {})
