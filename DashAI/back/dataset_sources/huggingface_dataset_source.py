"""HuggingFace Hub dataset source for DashAI."""

import logging
import re
from typing import Any, Final
from urllib.parse import parse_qs, urlsplit

from DashAI.back.core.utils import MultilingualString
from DashAI.back.dataset_sources.base_dataset_source import (
    BaseDatasetSource,
    DatasetEntry,
    SearchPage,
    shorten_description,
)

log = logging.getLogger(__name__)

_CARD_METADATA = re.compile(r"\A\s*---\s*\n.*?\n---\s*(?:\n|\Z)", re.DOTALL)


def _get(path: str, params: dict[str, Any] | None = None) -> Any:
    """Make one request to HuggingFace Hub with the session of its library.

    Parameters
    ----------
    path : str
        What to ask for, starting with a slash.
    params : dict or None, optional
        Query parameters.

    Returns
    -------
    httpx.Response
        The answer.

    Raises
    ------
    HfHubHTTPError
        If the answer is an error.
    """
    from huggingface_hub import HfApi, get_session
    from huggingface_hub.utils import build_hf_headers, hf_raise_for_status

    answer = get_session().get(
        f"{HfApi().endpoint}{path}",
        params=params,
        headers=build_hf_headers(),
        timeout=30,
    )
    hf_raise_for_status(answer)
    return answer


def _license(tags: list[str] | None) -> str | None:
    """Read the licence of a dataset, which the Hub sends as a tag.

    Parameters
    ----------
    tags : list of str or None
        Tags of the dataset, such as ``"license:mit"``.

    Returns
    -------
    str or None
        The licences it declares, separated by commas. None if it has none.
    """
    prefix = "license:"
    names = [tag[len(prefix) :] for tag in tags or [] if tag.startswith(prefix)]
    return ", ".join(filter(None, names)) or None


class HuggingFaceDatasetSource(BaseDatasetSource):
    """Dataset source that fetches public datasets from HuggingFace Hub.

    No authentication is required for public datasets.  A listing asks the Hub
    API directly instead of ``HfApi.list_datasets``, because the latter hides
    the cursor of the next page and would read every earlier page again.
    """

    OPTIONAL_CREDENTIALS = ["HuggingFaceCredential"]

    DISPLAY_NAME: Final = MultilingualString(
        en="HuggingFace Hub",
        es="HuggingFace Hub",
        zh="HuggingFace Hub",
        de="HuggingFace Hub",
        pt="HuggingFace Hub",
    )
    DESCRIPTION: Final = MultilingualString(
        en=(
            "HuggingFace Hub is the largest open repository of machine learning "
            "datasets, hosting hundreds of thousands of community-contributed "
            "collections across NLP, computer vision, audio, and tabular tasks. "
            "Datasets range from classic benchmarks to cutting-edge research "
            "splits, and many include multiple configurations or language "
            "variants. Search by name, download directly to dashAI, "
            "and start training in minutes. "
            "[https://huggingface.co/datasets](https://huggingface.co/datasets)"
        ),
        es=(
            "HuggingFace Hub es el repositorio abierto más grande de datasets "
            "para aprendizaje automático, con cientos de miles de colecciones "
            "aportadas por la comunidad para tareas de NLP, visión por "
            "computadora, audio y datos tabulares. Los datasets van desde "
            "benchmarks clásicos hasta particiones de investigación de vanguardia, "
            "y muchos incluyen múltiples configuraciones o variantes de idioma. "
            "Busca por nombre, descarga directamente a dashAI y comienza "
            "a entrenar en minutos. "
            "[https://huggingface.co/datasets](https://huggingface.co/datasets)"
        ),
        zh=(
            "HuggingFace Hub是最大的机器学习数据集开放仓库，托管了数十万个社区贡献的"
            "NLP、计算机视觉、音频和表格任务数据集。数据集涵盖经典基准到前沿研究划分，"
            "许多包含多种配置或语言变体。按名称搜索，直接下载到dashAI，数分钟内开始训练。"
            "[https://huggingface.co/datasets](https://huggingface.co/datasets)"
        ),
        de=(
            "HuggingFace Hub ist das größte offene Repository für maschinelles "
            "Lernen und hostet Hunderttausende von Community-Beiträgen zu NLP-, "
            "Computer-Vision-, Audio- und tabellarischen Aufgaben. Die Datensätze "
            "reichen von klassischen Benchmarks bis hin zu aktuellen "
            "Forschungsaufteilungen, viele mit mehreren Konfigurationen oder "
            "Sprachvarianten. Nach Name suchen, direkt in dashAI herunterladen "
            "und in Minuten mit dem Training beginnen. "
            "[https://huggingface.co/datasets](https://huggingface.co/datasets)"
        ),
        pt=(
            "HuggingFace Hub e o maior repositorio aberto de conjuntos de dados "
            "para aprendizado de maquina, hospedando centenas de milhares de "
            "colecoes contribuidas pela comunidade para tarefas de NLP, visao "
            "computacional, audio e dados tabulares. Os conjuntos de dados variam "
            "de benchmarks classicos a divisoes de pesquisa de ponta, e muitos "
            "incluem multiplas configuracoes ou variantes de idioma. Pesquise por "
            "nome, baixe diretamente para o dashAI e comece a treinar em minutos. "
            "[https://huggingface.co/datasets](https://huggingface.co/datasets)"
        ),
    )

    def search(
        self,
        query: str,
        limit: int = 20,
        cursor: str | None = None,
        **filters: Any,
    ) -> SearchPage:
        """Return public HuggingFace datasets matching a query.

        Parameters
        ----------
        query : str
            Search string.
        limit : int, optional
            Maximum number of results, by default 20.
        cursor : str or None, optional
            Cursor that the Hub gave with the previous page.  ``None`` fetches
            the first page.
        **filters : Any
            Supported keys:
              tags (list[str]): Filter by HuggingFace tag strings.
                A dataset must have all of them.

        Returns
        -------
        SearchPage
            Matching datasets and cursor for the next page (or ``None``).
        """
        try:
            tags: list[str] = filters.get("tags") or []
            params: dict[str, Any] = {
                "limit": limit,
                "expand": ["description", "tags", "mainSize"],
            }
            if query:
                params["search"] = query
            if tags:
                params["filter"] = tags
            if cursor:
                params["cursor"] = cursor
            answer = _get("/api/datasets", params)

            entries = [
                DatasetEntry(
                    id=item["id"],
                    name=item["id"].split("/")[-1],
                    description=shorten_description(item.get("description")),
                    tags=list(item.get("tags") or []),
                    size_bytes=item.get("mainSize"),
                    url=f"https://huggingface.co/datasets/{item['id']}",
                    source=self.__class__.__name__,
                    license=_license(item.get("tags")),
                )
                for item in answer.json()
            ]

            next_url = answer.links.get("next", {}).get("url", "")
            next_cursor = parse_qs(urlsplit(next_url).query).get("cursor", [None])[0]
            return SearchPage(entries=entries, next_cursor=next_cursor)
        except Exception:
            log.exception("Error searching HuggingFace datasets")
            return SearchPage()

    def get_info(self, dataset_id: str) -> "DatasetEntry | None":
        """Return the full description of a single HuggingFace dataset.

        The full text is the dataset card: the Hub API cuts the description to
        some 600 characters.  The size and tags are left to the listing, which
        already gives them.  Only a dataset without a readable card costs a
        second request, for what the Hub API says about it.

        Parameters
        ----------
        dataset_id : str
            HuggingFace dataset identifier in ``"namespace/repo"`` form.

        Returns
        -------
        DatasetEntry or None
            Metadata entry, or None on error.
        """
        from huggingface_hub import HfApi
        from huggingface_hub.utils import HfHubHTTPError, validate_repo_id

        try:
            validate_repo_id(dataset_id)
            try:
                card = _get(f"/datasets/{dataset_id}/raw/main/README.md").text
            except HfHubHTTPError:
                card = ""
            description = _CARD_METADATA.sub("", card.replace("\r\n", "\n")).strip()
            tags: list[str] = []
            size_bytes = None
            if not description:
                item = HfApi().dataset_info(dataset_id)
                description = item.description or ""
                tags = list(item.tags or [])
                size_bytes = item.used_storage
            return DatasetEntry(
                id=dataset_id,
                name=dataset_id.split("/")[-1],
                description=description,
                tags=tags,
                size_bytes=size_bytes,
                url=f"https://huggingface.co/datasets/{dataset_id}",
                source=self.__class__.__name__,
                license=_license(tags),
            )
        except Exception:
            log.debug("Could not fetch info for HuggingFace dataset %s", dataset_id)
            return None

    def download_dataset(self, dataset_id: str, temp_path: str) -> str:
        """Download the raw dataset files from HuggingFace Hub.

        Parameters
        ----------
        dataset_id : str
            HuggingFace dataset identifier (e.g. ``"stanfordnlp/imdb"``).
        temp_path : str
            Local directory to download into.

        Returns
        -------
        str
            Path to the directory containing the downloaded files.
        """
        from huggingface_hub import snapshot_download

        # Apply the HuggingFace credential if one is stored; this is a no-op for
        # public datasets and only matters for gated/private ones.
        self.get_credential("HuggingFaceCredential").apply()

        snapshot_download(
            repo_id=dataset_id,
            repo_type="dataset",
            local_dir=temp_path,
            ignore_patterns=["*.md", "*.gitattributes", ".gitattributes"],
        )
        return temp_path
