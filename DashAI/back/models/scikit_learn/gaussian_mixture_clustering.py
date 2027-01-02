"""DashAI Gaussian Mixture Model (GMM) clustering model."""

from typing import TYPE_CHECKING

from sklearn.mixture import GaussianMixture as _GaussianMixture

from DashAI.back.core.schema_fields import (
    enum_field,
    int_field,
    schema_field,
)
from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.clustering_model import AssignsNewRows
from DashAI.back.models.scikit_learn.sklearn_like_clusterer import (
    SklearnLikeClusterer,
)

if TYPE_CHECKING:
    from numpy import ndarray

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset


class GaussianMixtureClusteringSchema(BaseSchema):
    """Schema that configures the Gaussian Mixture Model clustering model.

    GMM models the data as a weighted sum of Gaussian distributions. Each
    sample is assigned a soft membership probability for every component and is
    labelled with the highest-probability component. Unlike centroid-based
    algorithms, GMM supports elliptical cluster shapes and exposes BIC/AIC for
    model selection.
    """

    n_components: schema_field(
        int_field(ge=1),
        placeholder=2,
        description=MultilingualString(
            en="Number of Gaussian components (clusters) to fit.",
            es="Número de componentes gaussianas (clusters) a ajustar.",
            pt="Número de componentes gaussianas (clusters) a ajustar.",
            de="Anzahl der anzupassenden Gauß-Komponenten (Cluster).",
            zh="要拟合的高斯成分（聚类）数量。",
        ),
        alias=MultilingualString(
            en="Components",
            es="Componentes",
            pt="Componentes",
            de="Komponenten",
            zh="成分数",
        ),
    )  # type: ignore
    covariance_type: schema_field(
        enum_field(
            ["full", "tied", "diag", "spherical"],
            labels={
                "full": MultilingualString(
                    en="Full, each cluster its own shape",
                    es="Completa, cada clúster con su forma",
                    pt="Completa, cada cluster com sua forma",
                    de="Voll, jeder Cluster eigene Form",
                    zh="完全，每个簇各自形状",
                ),
                "tied": MultilingualString(
                    en="Tied, one shape for all clusters",
                    es="Compartida, una forma para todos",
                    pt="Compartilhada, uma forma para todos",
                    de="Gemeinsam, eine Form für alle",
                    zh="共享，所有簇同一形状",
                ),
                "diag": MultilingualString(
                    en="Diagonal, along the axes",
                    es="Diagonal, alineada con los ejes",
                    pt="Diagonal, alinhada aos eixos",
                    de="Diagonal, achsenparallel",
                    zh="对角，与坐标轴对齐",
                ),
                "spherical": MultilingualString(
                    en="Spherical, one variance per cluster",
                    es="Esférica, una varianza por clúster",
                    pt="Esférica, uma variância por cluster",
                    de="Sphärisch, eine Varianz je Cluster",
                    zh="球形，每个簇一个方差",
                ),
            },
        ),
        "full",
        description=MultilingualString(
            en=(
                "Shape of covariance matrices. “Full, each cluster its own shape” is "
                "most flexible; “Spherical, one variance per cluster” is most "
                "constrained."
            ),
            es=(
                "Forma de las matrices de covarianza. “Completa, cada clúster con su "
                "forma” es la más flexible; “Esférica, una varianza por clúster” es la "
                "más restringida."
            ),
            pt=(
                "Forma das matrizes de covariância. “Completa, cada cluster com sua "
                "forma” é a mais flexível; “Esférica, uma variância por cluster” é a "
                "mais restrita."
            ),
            de=(
                "Form der Kovarianzmatrizen. “Voll, jeder Cluster eigene Form” ist am "
                "flexibelsten; “Sphärisch, eine Varianz je Cluster” ist am stärksten "
                "eingeschränkt."
            ),
            zh=(
                "协方差矩阵的形状。“完全，每个簇各自形状”最灵活；“球形，"
                "每个簇一个方差”限制最多。"
            ),
        ),
        alias=MultilingualString(
            en="Covariance type",
            es="Tipo de covarianza",
            pt="Tipo de covariância",
            de="Kovarianztyp",
            zh="协方差类型",
        ),
    )  # type: ignore
    max_iter: schema_field(
        int_field(ge=1),
        placeholder=100,
        description=MultilingualString(
            en="Maximum number of EM algorithm iterations.",
            es="Número máximo de iteraciones del algoritmo EM.",
            pt="Número máximo de iterações do algoritmo EM.",
            de="Maximale Anzahl an Iterationen des EM-Algorithmus.",
            zh="EM算法的最大迭代次数。",
        ),
        alias=MultilingualString(
            en="Max iterations",
            es="Iteraciones máximas",
            pt="Iterações máximas",
            de="Max. Iterationen",
            zh="最大迭代次数",
        ),
    )  # type: ignore
    random_state: schema_field(
        int_field(ge=0),
        placeholder=0,
        description=MultilingualString(
            en="Random seed used for initialisation.",
            es="Semilla aleatoria usada para la inicialización.",
            pt="Semente aleatória usada para a inicialização.",
            de="Zufallsstartwert für die Initialisierung.",
            zh="用于初始化的随机种子。",
        ),
        alias=MultilingualString(
            en="Random state",
            es="Estado aleatorio",
            pt="Estado aleatório",
            de="Zufallszustand",
            zh="随机状态",
        ),
    )  # type: ignore


class GaussianMixtureClustering(SklearnLikeClusterer, _GaussianMixture, AssignsNewRows):
    """Gaussian Mixture Model clustering model for the Models module.

    GMM is a probabilistic unsupervised algorithm. It fits a mixture of
    Gaussian distributions to the data using the Expectation-Maximisation
    algorithm. Each sample is assigned to the component with the highest
    posterior probability, producing soft cluster memberships that enable
    richer analyses than hard assignments.

    Key hyperparameters include ``n_components`` (number of clusters),
    ``covariance_type`` (shape of covariance matrices), ``max_iter``
    (EM convergence budget), and ``random_state`` (seed). The implementation
    wraps scikit-learn's ``GaussianMixture`` estimator.

    References
    ----------
    - [1] Dempster, A. P., Laird, N. M., & Rubin, D. B. (1977). "Maximum
           likelihood from incomplete data via the EM algorithm."
    - [2] https://scikit-learn.org/stable/modules/generated/
           sklearn.mixture.GaussianMixture.html
    """

    SCHEMA = GaussianMixtureClusteringSchema
    DISPLAY_NAME = MultilingualString(
        en="Gaussian Mixture",
        es="Mezcla Gaussiana",
        pt="Mistura Gaussiana",
        de="Gaußsches Mischmodell",
        zh="高斯混合模型",
    )
    DESCRIPTION = MultilingualString(
        en="Probabilistic clustering using mixtures of Gaussian distributions.",
        es="Clustering probabilístico usando mezclas de distribuciones gaussianas.",
        pt="Clustering probabilístico usando misturas de distribuições gaussianas.",
        de="Probabilistisches Clustering mittels Mischungen von Gauß-Verteilungen.",
        zh="使用高斯分布混合的概率聚类方法。",
    )
    COLOR = "#FF7043"
    ICON = "BubbleChart"

    def __init__(self, **kwargs) -> None:
        """Initialise the model by forwarding all kwargs to the parent class.

        Parameters
        ----------
        **kwargs : dict
            Hyperparameter values forwarded to the parent sklearn wrapper. See
            the associated schema class for available keys and their defaults.
        """
        super().__init__(**kwargs)

    def assign_clusters(self, x: "DashAIDataset") -> "ndarray":
        """Assign each row to the most likely mixture component.

        Parameters
        ----------
        x : DashAIDataset
            Rows with the columns the model was fitted on.

        Returns
        -------
        numpy.ndarray
            One cluster label per row.
        """
        return self._predict_new_rows(x)
