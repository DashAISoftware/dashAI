"""OpenML dataset source for DashAI."""

import logging
import math
import os
from typing import Any, Final

import openml

from DashAI.back.core.utils import MultilingualString
from DashAI.back.dataset_sources.base_dataset_source import (
    BaseDatasetSource,
    DatasetEntry,
    SearchPage,
)
from DashAI.back.dataset_sources.public_file import save_public_file

log = logging.getLogger(__name__)


def _count(row: dict[str, Any], quality: str) -> int | None:
    """Read a count that OpenML measured on a dataset.

    Parameters
    ----------
    row : dict
        One dataset of a listing.
    quality : str
        Name of the quality, such as ``"NumberOfClasses"``.

    Returns
    -------
    int or None
        The count. None if OpenML does not send it, or sends the zero that
        stands for a dataset without classes.
    """
    value = row.get(quality)
    if value is None or not math.isfinite(value) or value < 1:
        return None
    return int(value)


def _text(value: Any) -> str | None:
    """Read a value that OpenML may leave out as text.

    Parameters
    ----------
    value : Any
        What OpenML sends: a text, a number or nothing.

    Returns
    -------
    str or None
        The value as text. None if it is empty.
    """
    return str(value).strip() or None if value is not None else None


class OpenMLDatasetSource(BaseDatasetSource):
    """Dataset source that fetches public datasets from OpenML.

    Uses the OpenML Python library - no authentication required.
    """

    DISPLAY_NAME: Final = MultilingualString(
        en="OpenML",
        es="OpenML",
        zh="OpenML",
        de="OpenML",
        pt="OpenML",
    )
    DESCRIPTION: Final = MultilingualString(
        en=(
            "OpenML is an open science platform dedicated to reproducible machine "
            "learning research. It hosts thousands of curated, benchmark-ready "
            "datasets widely used in academic papers and competitions, covering "
            "classification, regression, and clustering tasks. Datasets are "
            "standardized and versioned, making them ideal for comparing models "
            "and reproducing published results. Search by name and download "
            "directly to dashAI. "
            "[https://www.openml.org](https://www.openml.org)"
        ),
        es=(
            "OpenML es una plataforma de ciencia abierta dedicada a la "
            "investigación reproducible en aprendizaje automático. Aloja miles de "
            "datasets curados y listos para benchmarking, ampliamente utilizados "
            "en artículos académicos y competiciones, cubriendo tareas de "
            "clasificación, regresión y agrupamiento. Los datasets están "
            "estandarizados y versionados, lo que los hace ideales para comparar "
            "modelos y reproducir resultados publicados. Busca por nombre y "
            "descarga directamente a dashAI. "
            "[https://www.openml.org](https://www.openml.org)"
        ),
        zh=(
            "OpenML是一个致力于可重现机器学习研究的开放科学平台。"
            "它托管了数千个精心整理的基准就绪数据集，广泛用于学术论文和竞赛，"
            "涵盖分类、回归和聚类任务。数据集经过标准化和版本控制，"
            "非常适合比较模型和重现已发布结果。按名称搜索，直接下载到dashAI。"
            "[https://www.openml.org](https://www.openml.org)"
        ),
        de=(
            "OpenML ist eine Open-Science-Plattform für reproduzierbare "
            "maschinelle Lernforschung. Sie hostet Tausende kuratierter, "
            "benchmark-fähiger Datensätze, die in wissenschaftlichen Arbeiten "
            "und Wettbewerben weit verbreitet sind und Klassifikations-, "
            "Regressions- sowie Clustering-Aufgaben abdecken. Datensätze sind "
            "standardisiert und versioniert, was sie ideal zum Vergleich von "
            "Modellen und zur Reproduktion veröffentlichter Ergebnisse macht. "
            "Nach Namen suchen und direkt in dashAI herunterladen. "
            "[https://www.openml.org](https://www.openml.org)"
        ),
        pt=(
            "OpenML é uma plataforma de ciência aberta dedicada à pesquisa "
            "reproduzível em aprendizado de máquina. Hospeda milhares de "
            "conjuntos de dados curados e prontos para benchmarking, amplamente "
            "utilizados em artigos acadêmicos e competições, cobrindo tarefas de "
            "classificação, regressão e agrupamento. Os conjuntos de dados são "
            "padronizados e versionados, tornando-os ideais para comparar modelos "
            "e reproduzir resultados publicados. Pesquise por nome e baixe "
            "diretamente para o dashAI. "
            "[https://www.openml.org](https://www.openml.org)"
        ),
    )

    def search(
        self,
        query: str,
        limit: int = 20,
        cursor: str | None = None,
        **filters: Any,
    ) -> SearchPage:
        """Return active OpenML datasets matching a name query.

        The listing of OpenML brings the rows, columns, classes and version of
        each dataset, but no description, tags or licence. Those stay empty
        until ``get_info()`` asks for the dataset that the user opens.

        Parameters
        ----------
        query : str
            Dataset name search string.
        limit : int, optional
            Maximum number of results, by default 20.
        cursor : str or None, optional
            Opaque pagination token (encodes the numeric offset).  ``None``
            fetches the first page.
        **filters : Any
            Supported keys:
              tags (list[str]): Filter by OpenML tag. Only the first tag is
                used; OpenML's API accepts a single ``tag`` parameter.

        Returns
        -------
        SearchPage
            Matching datasets and cursor for the next page (or ``None``).
        """
        try:
            offset = int(cursor) if cursor else 0
            list_kwargs: dict[str, Any] = {
                "offset": offset,
                "size": limit + 1,
                "status": "active",
                "output_format": "dataframe",
            }
            if query:
                list_kwargs["data_name"] = query
            tags: list[str] = filters.get("tags") or []
            if tags:
                list_kwargs["tag"] = tags[0]
                if len(tags) > 1:
                    log.warning(
                        "OpenML supports only one tag filter; using %r, ignoring %r",
                        tags[0],
                        tags[1:],
                    )

            result = openml.datasets.list_datasets(**list_kwargs)

            rows = result.to_dict("records")

            entries = [
                DatasetEntry(
                    id=str(row["did"]),
                    name=row.get("name", "") or "",
                    description="",
                    tags=[],
                    size_bytes=None,
                    url=f"https://www.openml.org/d/{row['did']}",
                    source=self.__class__.__name__,
                    rows=_count(row, "NumberOfInstances"),
                    columns=_count(row, "NumberOfFeatures"),
                    classes=_count(row, "NumberOfClasses"),
                    version=_text(row.get("version")),
                )
                for row in rows
            ]
            has_next = len(entries) > limit
            if has_next:
                entries = entries[:limit]
            next_cursor = str(offset + limit) if has_next else None
            return SearchPage(entries=entries, next_cursor=next_cursor)
        except Exception:
            log.exception("Error searching OpenML datasets")
            return SearchPage()

    def get_info(self, dataset_id: str) -> DatasetEntry | None:
        """Return the description, tags, licence and version of a dataset.

        Parameters
        ----------
        dataset_id : str
            OpenML dataset ID (integer as string, e.g. ``"61"``).

        Returns
        -------
        DatasetEntry or None
            Full metadata entry, or None on error.
        """
        try:
            dataset = openml.datasets.get_dataset(
                int(dataset_id),
                download_data=False,
                download_qualities=False,
                download_features_meta_data=False,
            )
            tags = dataset.tag or []
            return DatasetEntry(
                id=dataset_id,
                name=dataset.name,
                description=dataset.description or "",
                tags=[tags] if isinstance(tags, str) else list(tags),
                size_bytes=None,
                url=f"https://www.openml.org/d/{dataset_id}",
                source=self.__class__.__name__,
                license=_text(dataset.licence),
                version=_text(dataset.version),
            )
        except Exception:
            log.debug("Could not fetch info for OpenML dataset %s", dataset_id)
            return None

    def download_dataset(self, dataset_id: str, temp_path: str) -> str:
        """Download an OpenML dataset's raw data file from its source URL.

        Resolves the dataset's data URL via the OpenML library, then downloads
        that file (typically ARFF) into ``temp_path``.

        Parameters
        ----------
        dataset_id : str
            OpenML dataset ID (integer as string, e.g. ``"61"``).
        temp_path : str
            Local directory to download into.

        Returns
        -------
        str
            Path to the downloaded data file inside ``temp_path``.
        """
        dataset = openml.datasets.get_dataset(
            int(dataset_id),
            download_data=False,
            download_qualities=False,
            download_features_meta_data=False,
        )
        url = dataset.url
        if not url:
            raise FileNotFoundError(
                f"OpenML returned no data URL for dataset '{dataset_id}'."
            )

        ext = os.path.splitext(url.split("?")[0])[1] or ".dat"
        out_path = os.path.join(temp_path, f"openml_{dataset_id}{ext}")
        save_public_file(url, out_path)
        return out_path
