import logging

from DashAI.back.converters.clustering.clustering import Clustering

# Document converters
from DashAI.back.converters.document.image_captioning import (
    ImageCaptioningConverter,
)
from DashAI.back.converters.document.item_filter import DocumentItemFilter
from DashAI.back.converters.document.language_filter import LanguageFilter
from DashAI.back.converters.document.ocr import OCRConverter
from DashAI.back.converters.document.surya_ocr import SuryaOCRConverter
from DashAI.back.converters.document.text_splitter import TextSplitter

# Hugging Face module
from DashAI.back.converters.hugging_face.image_embedding import (
    ImageEmbeddingConverter,
)
from DashAI.back.converters.hugging_face.summarizer import Summarizer
from DashAI.back.converters.hugging_face.text_embedding import (
    TEXT_EMBEDDING_CONVERTERS,
)
from DashAI.back.converters.hugging_face.tokenizer import TokenizerConverter
from DashAI.back.converters.hugging_face.translation import TRANSLATION_CONVERTERS

# Imbalanced_learn
from DashAI.back.converters.imbalanced_learn.random_under_sampler_converter import (
    RandomUnderSamplerConverter,
)
from DashAI.back.converters.imbalanced_learn.smote_converter import SMOTEConverter
from DashAI.back.converters.imbalanced_learn.smoteenn_converter import SMOTEENNConverter

# Kernel approximation module
from DashAI.back.converters.scikit_learn.additive_chi_2_sampler import (
    AdditiveChi2Sampler,
)
from DashAI.back.converters.scikit_learn.bag_of_words import BagOfWordsConverter

# Preprocessing module
from DashAI.back.converters.scikit_learn.binarizer import Binarizer

# Decomposition module
from DashAI.back.converters.scikit_learn.fast_ica import FastICA

# Feature selection module
from DashAI.back.converters.scikit_learn.generic_univariate_select import (
    GenericUnivariateSelect,
)
from DashAI.back.converters.scikit_learn.incremental_pca import IncrementalPCA
from DashAI.back.converters.scikit_learn.knn_imputer import KNNImputer
from DashAI.back.converters.scikit_learn.label_encoder import LabelEncoder
from DashAI.back.converters.scikit_learn.max_abs_scaler import MaxAbsScaler
from DashAI.back.converters.scikit_learn.min_max_scaler import MinMaxScaler
from DashAI.back.converters.scikit_learn.missing_indicator import MissingIndicator
from DashAI.back.converters.scikit_learn.normalizer import Normalizer
from DashAI.back.converters.scikit_learn.nystroem import Nystroem
from DashAI.back.converters.scikit_learn.one_hot_encoder import OneHotEncoder
from DashAI.back.converters.scikit_learn.ordinal_encoder import OrdinalEncoder
from DashAI.back.converters.scikit_learn.pca import PCA
from DashAI.back.converters.scikit_learn.polynomial_features import PolynomialFeatures
from DashAI.back.converters.scikit_learn.rbf_sampler import RBFSampler
from DashAI.back.converters.scikit_learn.select_fdr import SelectFdr
from DashAI.back.converters.scikit_learn.select_fpr import SelectFpr
from DashAI.back.converters.scikit_learn.select_fwe import SelectFwe
from DashAI.back.converters.scikit_learn.select_k_best import SelectKBest
from DashAI.back.converters.scikit_learn.select_percentile import SelectPercentile

# Impute module
from DashAI.back.converters.scikit_learn.simple_imputer import SimpleImputer
from DashAI.back.converters.scikit_learn.skewed_chi_2_sampler import SkewedChi2Sampler
from DashAI.back.converters.scikit_learn.standard_scaler import StandardScaler
from DashAI.back.converters.scikit_learn.tf_idf import TFIDFConverter
from DashAI.back.converters.scikit_learn.truncated_svd import TruncatedSVD
from DashAI.back.converters.scikit_learn.variance_threshold import VarianceThreshold
from DashAI.back.converters.segmentation.sam3_segment_converter import (
    SAM3SegmentConverter,
)

# Simple converters
from DashAI.back.converters.simple_converters.character_replacer import (
    CharacterReplacer,
)
from DashAI.back.converters.simple_converters.column_arithmetic import ColumnArithmetic
from DashAI.back.converters.simple_converters.column_concat import ColumnConcat
from DashAI.back.converters.simple_converters.column_remover import ColumnRemover
from DashAI.back.converters.simple_converters.date_features import (
    DateFeaturesConverter,
)
from DashAI.back.converters.simple_converters.date_range import DateRangeConverter
from DashAI.back.converters.simple_converters.nan_remover import NanRemover
from DashAI.back.converters.simple_converters.numeric_expansion import NumericExpansion
from DashAI.back.converters.simple_converters.regex_replacer import RegexReplacer
from DashAI.back.converters.simple_converters.text_cleaner import TextCleaner
from DashAI.back.converters.simple_converters.time_resampler import (
    TimeResamplerConverter,
)
from DashAI.back.converters.simple_converters.time_series_window import (
    TimeSeriesWindowConverter,
)
from DashAI.back.converters.simple_converters.type_cast import TypeCast

# Credentials
from DashAI.back.credentials.huggingface_credential import HuggingFaceCredential
from DashAI.back.credentials.kaggle_credential import KaggleCredential

# DataLoaders
from DashAI.back.dataloaders.classes.arff_dataloader import ARFFDataLoader
from DashAI.back.dataloaders.classes.csv_dataloader import CSVDataLoader
from DashAI.back.dataloaders.classes.excel_dataloader import ExcelDataLoader
from DashAI.back.dataloaders.classes.image_dataloader import ImageDataLoader
from DashAI.back.dataloaders.classes.json_dataloader import JSONDataLoader
from DashAI.back.dataloaders.classes.pdfminer_document_dataloader import (
    PdfMinerDocumentDataLoader,
)
from DashAI.back.dataloaders.classes.pdfplumber_document_dataloader import (
    PdfPlumberDocumentDataLoader,
)
from DashAI.back.dataloaders.classes.plain_text_document_dataloader import (
    PlainTextDocumentDataLoader,
)
from DashAI.back.dataloaders.classes.pypdf_document_dataloader import (
    PypdfDocumentDataLoader,
)
from DashAI.back.dataloaders.classes.python_docx_document_dataloader import (
    PythonDocxDocumentDataLoader,
)
from DashAI.back.dataloaders.classes.unstructured_document_dataloader import (
    UnstructuredDocumentDataLoader,
)

# Dataset Sources
from DashAI.back.dataset_sources.huggingface_dataset_source import (
    HuggingFaceDatasetSource,
)
from DashAI.back.dataset_sources.kaggle_dataset_source import KaggleDatasetSource
from DashAI.back.dataset_sources.openml_dataset_source import OpenMLDatasetSource
from DashAI.back.dataset_sources.zenodo_dataset_source import ZenodoDatasetSource

# Evaluation Strategies
from DashAI.back.evaluation.cv import CrossValidationEvaluationStrategy
from DashAI.back.evaluation.forecasting_cv import (
    ForecastingCrossValidationEvaluationStrategy,
)
from DashAI.back.evaluation.forecasting_holdout import (
    ForecastingHoldoutEvaluationStrategy,
)
from DashAI.back.evaluation.full_dataset import FullDatasetEvaluationStrategy
from DashAI.back.evaluation.holdout import HoldoutEvaluationStrategy

# Explainers
from DashAI.back.explainability.explainers.contrastive_shap import ContrastiveShap
from DashAI.back.explainability.explainers.dice_counterfactual import (
    DiceCounterfactual,
)
from DashAI.back.explainability.explainers.grad_cam import GradCam
from DashAI.back.explainability.explainers.kernel_shap import KernelShap
from DashAI.back.explainability.explainers.lime_text import LimeText
from DashAI.back.explainability.explainers.nearest_counterfactual import (
    NearestCounterfactual,
)
from DashAI.back.explainability.explainers.occlusion_saliency import OcclusionSaliency
from DashAI.back.explainability.explainers.partial_dependence import PartialDependence
from DashAI.back.explainability.explainers.permutation_feature_importance import (
    PermutationFeatureImportance,
)
from DashAI.back.explainability.explainers.regression_kernel_shap import (
    RegressionKernelShap,
)
from DashAI.back.explainability.explainers.regression_partial_dependence import (
    RegressionPartialDependence,
)
from DashAI.back.explainability.explainers.regression_permutation_feature_importance import (  # noqa: E501
    RegressionPermutationFeatureImportance,
)
from DashAI.back.explainability.explainers.token_ablation import TokenAblation

# Explorers
from DashAI.back.exploration.explorers.autocorrelation_plot import (
    AutocorrelationExplorer,
)
from DashAI.back.exploration.explorers.box_plot import BoxPlotExplorer
from DashAI.back.exploration.explorers.class_overlap import ClassOverlapExplorer
from DashAI.back.exploration.explorers.cluster_distribution import (
    ClusterDistributionExplorer,
)
from DashAI.back.exploration.explorers.clustering_heatmap import (
    ClusteringHeatmapExplorer,
)
from DashAI.back.exploration.explorers.clustering_profile import (
    ClusteringProfileExplorer,
)
from DashAI.back.exploration.explorers.clustering_scatter import (
    ClusteringScatterExplorer,
)
from DashAI.back.exploration.explorers.contour_plot import ContourPlotExplorer
from DashAI.back.exploration.explorers.corr_matrix import CorrelationMatrixExplorer
from DashAI.back.exploration.explorers.cov_matrix import CovarianceMatrixExplorer
from DashAI.back.exploration.explorers.dendrogram import DendrogramExplorer
from DashAI.back.exploration.explorers.density_heatmap import DensityHeatmapExplorer
from DashAI.back.exploration.explorers.describe_explorer import DescribeExplorer
from DashAI.back.exploration.explorers.ecdf_plot import ECDFPlotExplorer
from DashAI.back.exploration.explorers.funnel_chart import FunnelChartExplorer
from DashAI.back.exploration.explorers.histogram_plot import HistogramPlotExplorer
from DashAI.back.exploration.explorers.multibox_plot import MultiColumnBoxPlotExplorer
from DashAI.back.exploration.explorers.named_entities import (
    NamedEntitiesExplorer,
)
from DashAI.back.exploration.explorers.parallel_categories import (
    ParallelCategoriesExplorer,
)
from DashAI.back.exploration.explorers.parallel_cordinates import (
    ParallelCordinatesExplorer,
)
from DashAI.back.exploration.explorers.pie_chart import PieChartExplorer
from DashAI.back.exploration.explorers.radar_chart import RadarChartExplorer
from DashAI.back.exploration.explorers.sankey_diagram import SankeyDiagramExplorer
from DashAI.back.exploration.explorers.scatter_3d_plot import Scatter3DPlotExplorer
from DashAI.back.exploration.explorers.scatter_matrix import ScatterMatrixExplorer
from DashAI.back.exploration.explorers.scatter_plot import ScatterPlotExplorer
from DashAI.back.exploration.explorers.seasonal_decomposition import (
    SeasonalDecompositionExplorer,
)
from DashAI.back.exploration.explorers.silhouette_plot import SilhouettePlotExplorer
from DashAI.back.exploration.explorers.sunburst import SunburstExplorer
from DashAI.back.exploration.explorers.surface_plot import SurfacePlotExplorer
from DashAI.back.exploration.explorers.ternary_plot import TernaryPlotExplorer
from DashAI.back.exploration.explorers.text_statistics import (
    TextStatisticsExplorer,
)
from DashAI.back.exploration.explorers.time_index_audit import TimeIndexAuditExplorer
from DashAI.back.exploration.explorers.time_series_plot import (
    TimeSeriesPlotExplorer,
)
from DashAI.back.exploration.explorers.top_terms import TopTermsExplorer
from DashAI.back.exploration.explorers.treemap import TreemapExplorer
from DashAI.back.exploration.explorers.violin_plot import ViolinPlotExplorer
from DashAI.back.exploration.explorers.wordcloud import WordcloudExplorer

# Jobs
from DashAI.back.job.component_download_job import ComponentDownloadJob
from DashAI.back.job.converter_job import ConverterJob
from DashAI.back.job.datafile_job import DatafileJob
from DashAI.back.job.dataset_job import DatasetJob
from DashAI.back.job.document_job import DocumentJob
from DashAI.back.job.explainer_job import ExplainerJob
from DashAI.back.job.explorer_job import ExplorerJob
from DashAI.back.job.generative_job import GenerativeJob
from DashAI.back.job.model_job import ModelJob
from DashAI.back.job.predict_job import PredictJob
from DashAI.back.job.RAG_job import RAGJob
from DashAI.back.job.report_job import ReportJob

# Metrics
from DashAI.back.metrics.classification.accuracy import Accuracy
from DashAI.back.metrics.classification.balanced_accuracy import BalancedAccuracy
from DashAI.back.metrics.classification.cohen_kappa import CohenKappa
from DashAI.back.metrics.classification.f1 import F1
from DashAI.back.metrics.classification.hamming_distance import HammingDistance
from DashAI.back.metrics.classification.log_loss import LogLoss
from DashAI.back.metrics.classification.matthews_corrcoef import MatthewsCorrCoef
from DashAI.back.metrics.classification.precision import Precision
from DashAI.back.metrics.classification.recall import Recall
from DashAI.back.metrics.classification.roc_auc import ROCAUC
from DashAI.back.metrics.clustering.calinski_harabasz import CalinskiHarabasz
from DashAI.back.metrics.clustering.davies_bouldin import DaviesBouldin
from DashAI.back.metrics.clustering.silhouette import Silhouette
from DashAI.back.metrics.forecasting.interval_coverage import IntervalCoverage
from DashAI.back.metrics.regression.explained_variance import ExplainedVariance
from DashAI.back.metrics.regression.mae import MAE
from DashAI.back.metrics.regression.mape import MAPE
from DashAI.back.metrics.regression.median_absolute_error import MedianAbsoluteError
from DashAI.back.metrics.regression.mse import MSE
from DashAI.back.metrics.regression.r2 import R2
from DashAI.back.metrics.regression.rmse import RMSE
from DashAI.back.metrics.regression.smape import SMAPE
from DashAI.back.metrics.translation.bleu import Bleu
from DashAI.back.metrics.translation.chrf import Chrf
from DashAI.back.metrics.translation.ter import Ter
from DashAI.back.models.cnn_image_classifier import CNNImageClassifier
from DashAI.back.models.efficientnet_b0_image_classifier import (
    EfficientNetB0ImageClassifier,
)

# Models
from DashAI.back.models.faiss.faiss_dbscan_clustering import FaissDBSCANClustering
from DashAI.back.models.faiss.faiss_kmeans_clustering import FaissKMeansClustering
from DashAI.back.models.forecasting.arima import ARIMA
from DashAI.back.models.forecasting.drift import DriftForecaster
from DashAI.back.models.forecasting.exponential_smoothing import ExponentialSmoothing
from DashAI.back.models.forecasting.mean import MeanForecaster
from DashAI.back.models.forecasting.naive import NaiveForecaster
from DashAI.back.models.forecasting.recursive_regression import (
    RecursiveRegressionForecaster,
)
from DashAI.back.models.forecasting.seasonal_naive import SeasonalNaiveForecaster
from DashAI.back.models.forecasting.theta import Theta
from DashAI.back.models.hugging_face.albert_transformer import AlbertTransformer
from DashAI.back.models.hugging_face.bert_transformer import BertTransformer
from DashAI.back.models.hugging_face.bertin_transformer import BertinTransformer
from DashAI.back.models.hugging_face.beto_transformer import BetoTransformer
from DashAI.back.models.hugging_face.deberta_v3_transformer import DebertaV3Transformer
from DashAI.back.models.hugging_face.distilbert_transformer import DistilBertTransformer
from DashAI.back.models.hugging_face.electra_transformer import ElectraTransformer
from DashAI.back.models.hugging_face.llama_model import (
    Llama31_8BInstruct,
    Llama32_1BInstruct,
    Llama32_3BInstruct,
)
from DashAI.back.models.hugging_face.m2m100_transformer import M2M100Transformer
from DashAI.back.models.hugging_face.minilm_transformer import MiniLMTransformer
from DashAI.back.models.hugging_face.mistral_model import (
    Mistral7BInstructV03,
    MistralNemoInstruct2407,
)
from DashAI.back.models.hugging_face.mixtral_model import (
    Mixtral8x7BInstructQ2K,
    Mixtral8x7BInstructQ4KM,
)
from DashAI.back.models.hugging_face.modernbert_transformer import ModernBertTransformer
from DashAI.back.models.hugging_face.multilingual_bert_transformer import (
    MultilingualBertTransformer,
)
from DashAI.back.models.hugging_face.nllb_transformer import NllbTransformer
from DashAI.back.models.hugging_face.opus_mt_en_de_transformer import (
    OpusMtEnDeTransformer,
)
from DashAI.back.models.hugging_face.opus_mt_en_es_transformer import (
    OpusMtEnESTransformer,
)
from DashAI.back.models.hugging_face.opus_mt_en_fr_transformer import (
    OpusMtEnFrTransformer,
)
from DashAI.back.models.hugging_face.opus_mt_en_roa_transformer import (
    OpusMtEnRoaTransformer,
)
from DashAI.back.models.hugging_face.opus_mt_es_en_transformer import (
    OpusMtEsENTransformer,
)
from DashAI.back.models.hugging_face.opus_mt_fr_en_transformer import (
    OpusMtFrEnTransformer,
)
from DashAI.back.models.hugging_face.opus_mt_roa_en_transformer import (
    OpusMtRoaEnTransformer,
)
from DashAI.back.models.hugging_face.phi_4_mini_instruct_model import (
    Phi4MiniInstructModel,
)
from DashAI.back.models.hugging_face.pixart_sigma_model import PixArtSigma
from DashAI.back.models.hugging_face.qwen_model import (
    Qwen3_8B,
    Qwen25_05BInstruct,
    Qwen25_3BInstruct,
    Qwen25_7BInstruct,
    Qwen25_15BInstruct,
)
from DashAI.back.models.hugging_face.roberta_transformer import RobertaTransformer
from DashAI.back.models.hugging_face.sd15_depth_controlnet_model import (
    SD15DepthControlNetModel,
)
from DashAI.back.models.hugging_face.sd15_hed_controlnet_model import (
    SD15HEDControlNetModel,
)
from DashAI.back.models.hugging_face.sd15_openpose_controlnet_model import (
    SD15OpenPoseControlNetModel,
)
from DashAI.back.models.hugging_face.sdxl_canny_controlnet_model import (
    SDXLCannyControlNetModel,
)
from DashAI.back.models.hugging_face.sdxl_turbo_model import SDXLTurboModel
from DashAI.back.models.hugging_face.smol_lm_model import (
    SmolLM2_17BInstruct,
    SmolLM2_360MInstruct,
)
from DashAI.back.models.hugging_face.stable_diffusion_v1_depth_controlnet import (
    StableDiffusionXLV1ControlNet,
)
from DashAI.back.models.hugging_face.stable_diffusion_v2_model import (
    StableDiffusion2,
    StableDiffusion2_512,
    StableDiffusion21,
    StableDiffusion21_512,
)
from DashAI.back.models.hugging_face.stable_diffusion_v3_model import (
    StableDiffusion3Medium,
    StableDiffusion35Large,
    StableDiffusion35LargeTurbo,
    StableDiffusion35Medium,
)
from DashAI.back.models.hugging_face.stable_diffusion_xl_model import (
    RealVisXLV4,
    StableDiffusionXL,
)
from DashAI.back.models.hugging_face.t5_small_transformer import T5SmallTransformer
from DashAI.back.models.hugging_face.tongyi_z_image_model import (
    TongyiZImage,
    TongyiZImageTurbo,
)
from DashAI.back.models.hugging_face.xlm_roberta_transformer import (
    XlmRobertaTransformer,
)
from DashAI.back.models.hugging_face.xlnet_transformer import XlnetTransformer
from DashAI.back.models.lenet5_image_classifier import LeNet5ImageClassifier
from DashAI.back.models.mlp_image_classifier import MLPImageClassifier
from DashAI.back.models.RAG.chunking_models import (
    CharacterChunkModel,
    RecursiveCharacterChunkModel,
    TokenChunkModel,
)
from DashAI.back.models.RAG.prompts import (
    CustomRAGGenerationPrompt,
    DefaultQARAGGenerationPrompt,
    DefaultRAGGenerationPrompt,
)
from DashAI.back.models.RAG.prompts.evaluation import (
    CustomAgenticRerankerPrompt,
    CustomAgenticRetrieverPrompt,
    DefaultAgenticRerankerPrompt,
    DefaultAgenticRetrieverPrompt,
)
from DashAI.back.models.RAG.prompts.transformation import (
    CustomQueryDecompositionPrompt,
    CustomQueryExpansionPrompt,
    CustomQueryRewritingPrompt,
    DefaultQueryDecompositionPrompt,
    DefaultQueryExpansionPrompt,
    DefaultQueryRewritingPrompt,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_ensemble_retriever import (  # noqa: E501
    AgenticEnsembleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_reranker_retriever import (
    AgenticRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_single_retriever import (
    AgenticSingleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.mmr_reranker_retriever import (
    MMRRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
    ParallelRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.sequential_retriever import (
    SequentialRetriever,
)
from DashAI.back.models.RAG.retrievers.cross_encoder import (
    SentenceTransformerCrossEncoderRetriever,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    DenseEmbeddingRetriever,
)
from DashAI.back.models.RAG.retrievers.similarity import (
    CosineSimilarity,
    EuclideanSimilarity,
    ManhattanSimilarity,
)
from DashAI.back.models.RAG.retrievers.sparse.bm25_retriever import (
    BM25Retriever,
)
from DashAI.back.models.RAG.retrievers.sparse.tfidf_retriever import (
    TFIDFRetriever,
)
from DashAI.back.models.RAG.retrievers.vector_database import (
    FAISSFlatVectorDatabase,
    FAISSHNSWVectorDatabase,
    FAISSIVFVectorDatabase,
    InMemoryVectorDatabase,
)
from DashAI.back.models.RAG.transformation import (
    LLMQueryDecomposer,
    LLMQueryExpander,
    LLMQueryRewriter,
)
from DashAI.back.models.resnet18_image_classifier import ResNet18ImageClassifier
from DashAI.back.models.resnet50_image_classifier import ResNet50ImageClassifier
from DashAI.back.models.scikit_learn.adaboost_classifier import AdaBoostClassifier
from DashAI.back.models.scikit_learn.adaboost_regression import AdaBoostRegression
from DashAI.back.models.scikit_learn.agglomerative_clustering import (
    AgglomerativeClustering,
)
from DashAI.back.models.scikit_learn.bagging_classifier import BaggingClassifier
from DashAI.back.models.scikit_learn.bayesian_ridge_regression import (
    BayesianRidgeRegression,
)
from DashAI.back.models.scikit_learn.bow_text_classification_model import (
    BagOfWordsTextClassificationModel,
)
from DashAI.back.models.scikit_learn.dbscan_clustering import DBSCANClustering
from DashAI.back.models.scikit_learn.decision_tree_classifier import (
    DecisionTreeClassifier,
)
from DashAI.back.models.scikit_learn.decision_tree_regression import (
    DecisionTreeRegression,
)
from DashAI.back.models.scikit_learn.dummy_classifier import DummyClassifier
from DashAI.back.models.scikit_learn.elastic_net_regression import ElasticNetRegression
from DashAI.back.models.scikit_learn.extra_trees_classifier import ExtraTreesClassifier
from DashAI.back.models.scikit_learn.extra_trees_regression import ExtraTreesRegression
from DashAI.back.models.scikit_learn.gaussian_mixture_clustering import (
    GaussianMixtureClustering,
)
from DashAI.back.models.scikit_learn.gaussian_nb import GaussianNB
from DashAI.back.models.scikit_learn.gradient_boosting_classifier import (
    GradientBoostingClassifier,
)
from DashAI.back.models.scikit_learn.gradient_boosting_regression import (
    GradientBoostingR,
)
from DashAI.back.models.scikit_learn.hdbscan_clustering import HDBSCANClustering
from DashAI.back.models.scikit_learn.hist_gradient_boosting_classifier import (
    HistGradientBoostingClassifier,
)
from DashAI.back.models.scikit_learn.hist_gradient_boosting_regression import (
    HistGradientBoostingRegression,
)
from DashAI.back.models.scikit_learn.k_neighbors_classifier import KNeighborsClassifier
from DashAI.back.models.scikit_learn.k_neighbors_regression import KNeighborsRegression
from DashAI.back.models.scikit_learn.kmeans_clustering import KMeansClustering
from DashAI.back.models.scikit_learn.lasso_regression import LassoRegression
from DashAI.back.models.scikit_learn.linear_regression import LinearRegression
from DashAI.back.models.scikit_learn.linear_svc_classifier import LinearSVCClassifier
from DashAI.back.models.scikit_learn.linearSVR import LinearSVR
from DashAI.back.models.scikit_learn.logistic_regression import LogisticRegression
from DashAI.back.models.scikit_learn.mlp_classifier import MLPClassifier
from DashAI.back.models.scikit_learn.mlp_regression import MLPRegression
from DashAI.back.models.scikit_learn.random_forest_classifier import (
    RandomForestClassifier,
)
from DashAI.back.models.scikit_learn.random_forest_regression import (
    RandomForestRegression,
)
from DashAI.back.models.scikit_learn.ridge_regression import RidgeRegression
from DashAI.back.models.scikit_learn.sgd_classifier import SGDClassifier
from DashAI.back.models.scikit_learn.spectral_clustering import SpectralClustering
from DashAI.back.models.scikit_learn.svc import SVC
from DashAI.back.models.scikit_learn.svr import SVR
from DashAI.back.models.scikit_learn.tfidf_logreg_text_classification_model import (
    TfIdfLogRegTextClassificationModel,
)

# Optimizers
from DashAI.back.optimizers.hyperopt_optimizer import HyperOptOptimizer
from DashAI.back.optimizers.optuna_optimizer import OptunaOptimizer

# Pipeline nodes
# Plugins
from DashAI.back.plugins.utils import get_available_plugins, plugin_refusals
from DashAI.back.reports.classification.confusion_matrix import ConfusionMatrix

# Reports
from DashAI.back.reports.classification.per_class_breakdown import (
    PerClassBreakdown,
)
from DashAI.back.reports.classification.precision_recall_curve import (
    PrecisionRecallCurve,
)
from DashAI.back.reports.classification.roc_curve import RocCurve
from DashAI.back.reports.forecasting.forecast_error_by_step import ForecastErrorByStep
from DashAI.back.reports.forecasting.forecast_vs_actual import ForecastVsActual
from DashAI.back.reports.forecasting.residual_autocorrelation import (
    ResidualAutocorrelation,
)
from DashAI.back.reports.forecasting.residuals_over_time import ResidualsOverTime
from DashAI.back.reports.regression.predicted_vs_actual import PredictedVsActual
from DashAI.back.reports.regression.residual_histogram import ResidualHistogram
from DashAI.back.reports.regression.residual_plot import ResidualPlot
from DashAI.back.reports.translation.length_comparison import LengthComparison
from DashAI.back.reports.translation.per_segment_comparison import (
    PerSegmentComparison,
)
from DashAI.back.reports.translation.segment_score_distribution import (
    SegmentScoreDistribution,
)
from DashAI.back.splitters.group_k_fold import GroupKFoldSplitter

# Splitters
from DashAI.back.splitters.holdout import HoldoutSplitter
from DashAI.back.splitters.k_fold import KFoldSplitter
from DashAI.back.splitters.leave_one_out import LeaveOneOutSplitter
from DashAI.back.splitters.repeated_k_fold import RepeatedKFoldSplitter
from DashAI.back.splitters.repeated_stratified_k_fold import (
    RepeatedStratifiedKFoldSplitter,
)
from DashAI.back.splitters.rolling_origin import RollingOriginSplitter
from DashAI.back.splitters.stratified_group_k_fold import StratifiedGroupKFoldSplitter
from DashAI.back.splitters.stratified_k_fold import StratifiedKFoldSplitter
from DashAI.back.splitters.temporal_holdout import TemporalHoldoutSplitter
from DashAI.back.statistical_tests.anova_test import AnovaTest
from DashAI.back.statistical_tests.corrected_paired_t_test import (
    CorrectedPairedTTest,
)
from DashAI.back.statistical_tests.friedman_test import (
    FriedmanTest,
)

# Statistical tests
from DashAI.back.statistical_tests.helper_tests.bartlett_test import BartlettTest
from DashAI.back.statistical_tests.helper_tests.levene_test import LeveneTest
from DashAI.back.statistical_tests.helper_tests.shapiro_test import ShapiroTest
from DashAI.back.statistical_tests.paired_t_test import PairedTTest
from DashAI.back.statistical_tests.post_hoc_tests.nemenyi_test import NemenyiTest
from DashAI.back.statistical_tests.post_hoc_tests.tukey_test import TukeyHSDTest
from DashAI.back.statistical_tests.wilcoxon_sr_test import (
    WilcoxonSRTest,
)

# Tasks
from DashAI.back.tasks.clustering_task import ClusteringTask
from DashAI.back.tasks.controlnet_task import ControlNetTask
from DashAI.back.tasks.image_classification_task import ImageClassificationTask

# Tasks
from DashAI.back.tasks.regression_task import RegressionTask
from DashAI.back.tasks.single_series_forecasting_task import (
    SingleSeriesForecastingTask,
)
from DashAI.back.tasks.tabular_classification_task import TabularClassificationTask
from DashAI.back.tasks.text_classification_task import TextClassificationTask
from DashAI.back.tasks.text_to_image_generation_task import TextToImageGenerationTask
from DashAI.back.tasks.text_to_text_generation_task import TextToTextGenerationTask
from DashAI.back.tasks.translation_task import TranslationTask

# Units
from DashAI.back.units.apply_converter_unit import ApplyConverterUnit
from DashAI.back.units.apply_cut_preprocessing_unit import ApplyCutPreprocessingUnit
from DashAI.back.units.apply_dataset_schema_unit import ApplyDatasetSchemaUnit
from DashAI.back.units.apply_document_pipeline_unit import (
    ApplyDocumentPipelineUnit,
)
from DashAI.back.units.apply_session_preprocessing_unit import (
    ApplySessionPreprocessingUnit,
)
from DashAI.back.units.backtest_forecaster_unit import BacktestForecasterUnit
from DashAI.back.units.build_forecaster_unit import BuildForecasterUnit
from DashAI.back.units.build_global_explainer_unit import BuildGlobalExplainerUnit
from DashAI.back.units.build_local_explainer_unit import BuildLocalExplainerUnit
from DashAI.back.units.build_manual_input_unit import BuildManualInputUnit
from DashAI.back.units.build_model_unit import BuildModelUnit
from DashAI.back.units.compute_dataset_metadata_unit import ComputeDatasetMetadataUnit
from DashAI.back.units.evaluate_model_to_artifact_unit import (
    EvaluateModelToArtifactUnit,
)
from DashAI.back.units.evaluate_model_unit import EvaluateModelUnit
from DashAI.back.units.fit_converter_unit import FitConverterUnit
from DashAI.back.units.fit_final_forecaster_unit import FitFinalForecasterUnit
from DashAI.back.units.fit_model_over_folds_unit import FitModelOverFoldsUnit
from DashAI.back.units.fit_model_over_nested_folds_unit import (
    FitModelOverNestedFoldsUnit,
)
from DashAI.back.units.fit_model_unit import FitModelUnit
from DashAI.back.units.fit_without_target_unit import FitWithoutTargetUnit
from DashAI.back.units.forecast_future_unit import ForecastFutureUnit
from DashAI.back.units.forecast_horizon_unit import ForecastHorizonUnit
from DashAI.back.units.generate_global_explanation_unit import (
    GenerateGlobalExplanationUnit,
)
from DashAI.back.units.generate_local_explanation_unit import (
    GenerateLocalExplanationUnit,
)
from DashAI.back.units.infer_dataset_types_unit import InferDatasetTypesUnit
from DashAI.back.units.load_datafile_dataset_unit import LoadDatafileDatasetUnit
from DashAI.back.units.load_dataset_unit import LoadDatasetUnit
from DashAI.back.units.load_run_model_unit import LoadRunModelUnit
from DashAI.back.units.load_trained_model_unit import LoadTrainedModelUnit
from DashAI.back.units.load_training_dataset_unit import LoadTrainingDatasetUnit
from DashAI.back.units.load_uploaded_dataset_unit import LoadUploadedDatasetUnit
from DashAI.back.units.parse_document_unit import ParseDocumentUnit
from DashAI.back.units.predict_unit import PredictUnit
from DashAI.back.units.prepare_and_fold_unit import PrepareAndFoldUnit
from DashAI.back.units.prepare_and_split_unit import PrepareAndSplitUnit
from DashAI.back.units.prepare_explanation_data_unit import PrepareExplanationDataUnit
from DashAI.back.units.prepare_future_unit import PrepareFutureUnit
from DashAI.back.units.prepare_series_unit import PrepareSeriesUnit
from DashAI.back.units.prepare_without_target_unit import PrepareWithoutTargetUnit
from DashAI.back.units.run_exploration_unit import RunExplorationUnit
from DashAI.back.units.save_dataset_to_path_unit import SaveDatasetToPathUnit
from DashAI.back.units.save_dataset_unit import SaveDatasetUnit
from DashAI.back.units.save_document_to_path_unit import SaveDocumentToPathUnit
from DashAI.back.units.save_exploration_unit import SaveExplorationUnit
from DashAI.back.units.save_forecasts_plot_unit import SaveForecastsPlotUnit
from DashAI.back.units.save_forecasts_unit import SaveForecastsUnit
from DashAI.back.units.save_model_unit import SaveModelUnit
from DashAI.back.units.save_prediction_unit import SavePredictionUnit
from DashAI.back.units.score_clusters_unit import ScoreClustersUnit
from DashAI.back.units.score_forecasts_unit import ScoreForecastsUnit
from DashAI.back.units.store_datafile_document_source_unit import (
    StoreDatafileDocumentSourceUnit,
)
from DashAI.back.units.store_uploaded_document_source_unit import (
    StoreUploadedDocumentSourceUnit,
)
from DashAI.back.units.transform_dataset_unit import TransformDatasetUnit
from DashAI.back.workflows import InferenceWorkflow, RAGWorkflow

log = logging.getLogger(__name__)


def get_initial_components():
    """
    Obtiene todos los componentes iniciales, incluyendo los básicos
    y los plugins instalados.

    Returns
    -------
    List[type]
        Lista de todas las clases de componentes disponibles
    """
    # Componentes básicos que siempre deben estar disponibles
    basic_components = [
        # Tasks
        TabularClassificationTask,
        TextClassificationTask,
        TranslationTask,
        RegressionTask,
        TextToImageGenerationTask,
        TextToTextGenerationTask,
        ControlNetTask,
        ImageClassificationTask,
        ClusteringTask,
        SingleSeriesForecastingTask,
        InferenceWorkflow,
        RAGWorkflow,
        # Models
        NaiveForecaster,
        MeanForecaster,
        DriftForecaster,
        SeasonalNaiveForecaster,
        ARIMA,
        ExponentialSmoothing,
        Theta,
        RecursiveRegressionForecaster,
        FaissDBSCANClustering,
        FaissKMeansClustering,
        AdaBoostClassifier,
        AlbertTransformer,
        AdaBoostRegression,
        BaggingClassifier,
        BagOfWordsTextClassificationModel,
        BertTransformer,
        BertinTransformer,
        BetoTransformer,
        BayesianRidgeRegression,
        DebertaV3Transformer,
        DecisionTreeClassifier,
        DecisionTreeRegression,
        AgglomerativeClustering,
        DBSCANClustering,
        GaussianMixtureClustering,
        HDBSCANClustering,
        SpectralClustering,
        DistilBertTransformer,
        DummyClassifier,
        ElasticNetRegression,
        ElectraTransformer,
        ExtraTreesClassifier,
        ExtraTreesRegression,
        GaussianNB,
        GradientBoostingClassifier,
        GradientBoostingR,
        HistGradientBoostingClassifier,
        HistGradientBoostingRegression,
        KNeighborsClassifier,
        KNeighborsRegression,
        KMeansClustering,
        LassoRegression,
        LinearRegression,
        LinearSVCClassifier,
        LinearSVR,
        Llama31_8BInstruct,
        Llama32_1BInstruct,
        Llama32_3BInstruct,
        LogisticRegression,
        M2M100Transformer,
        MiniLMTransformer,
        Mistral7BInstructV03,
        MistralNemoInstruct2407,
        Mixtral8x7BInstructQ2K,
        Mixtral8x7BInstructQ4KM,
        MultilingualBertTransformer,
        MLPClassifier,
        MLPRegression,
        ModernBertTransformer,
        NllbTransformer,
        OpusMtEnDeTransformer,
        OpusMtEnESTransformer,
        OpusMtEnFrTransformer,
        OpusMtEnRoaTransformer,
        OpusMtEsENTransformer,
        OpusMtFrEnTransformer,
        PixArtSigma,
        Qwen25_05BInstruct,
        Qwen25_15BInstruct,
        Qwen25_3BInstruct,
        Qwen25_7BInstruct,
        Qwen3_8B,
        OpusMtRoaEnTransformer,
        RandomForestClassifier,
        RobertaTransformer,
        RandomForestRegression,
        RidgeRegression,
        SD15DepthControlNetModel,
        SD15HEDControlNetModel,
        SD15OpenPoseControlNetModel,
        SDXLCannyControlNetModel,
        SDXLTurboModel,
        SGDClassifier,
        SmolLM2_360MInstruct,
        SmolLM2_17BInstruct,
        StableDiffusion2,
        StableDiffusion2_512,
        StableDiffusion21,
        StableDiffusion21_512,
        StableDiffusion3Medium,
        StableDiffusion35Medium,
        StableDiffusion35Large,
        StableDiffusion35LargeTurbo,
        StableDiffusionXL,
        RealVisXLV4,
        StableDiffusionXLV1ControlNet,
        Phi4MiniInstructModel,
        SVC,
        SVR,
        T5SmallTransformer,
        TfIdfLogRegTextClassificationModel,
        TongyiZImage,
        TongyiZImageTurbo,
        XlmRobertaTransformer,
        XlnetTransformer,
        MLPImageClassifier,
        CNNImageClassifier,
        LeNet5ImageClassifier,
        ResNet18ImageClassifier,
        ResNet50ImageClassifier,
        EfficientNetB0ImageClassifier,
        # Dataloaders
        ARFFDataLoader,
        CSVDataLoader,
        ExcelDataLoader,
        ImageDataLoader,
        JSONDataLoader,
        PypdfDocumentDataLoader,
        PdfPlumberDocumentDataLoader,
        PdfMinerDocumentDataLoader,
        PlainTextDocumentDataLoader,
        PythonDocxDocumentDataLoader,
        UnstructuredDocumentDataLoader,
        # Dataset Sources
        HuggingFaceDatasetSource,
        KaggleDatasetSource,
        OpenMLDatasetSource,
        ZenodoDatasetSource,
        # Credentials
        HuggingFaceCredential,
        KaggleCredential,
        # Metrics
        F1,
        Accuracy,
        BalancedAccuracy,
        Precision,
        Recall,
        Silhouette,
        DaviesBouldin,
        CalinskiHarabasz,
        Bleu,
        Ter,
        Chrf,
        MSE,
        RMSE,
        MAE,
        MAPE,
        SMAPE,
        # MASE is left out until its season is configured per session: today
        # each model scales it by its own season, so runs are not comparable.
        IntervalCoverage,
        R2,
        MedianAbsoluteError,
        ExplainedVariance,
        ROCAUC,
        LogLoss,
        HammingDistance,
        CohenKappa,
        MatthewsCorrCoef,
        # Optimizers
        OptunaOptimizer,
        HyperOptOptimizer,
        # Jobs
        ComponentDownloadJob,
        DatafileJob,
        ExplainerJob,
        ModelJob,
        ReportJob,
        ExplorerJob,
        PredictJob,
        ConverterJob,
        DatasetJob,
        DocumentJob,
        GenerativeJob,
        # Units
        LoadDatasetUnit,
        PrepareAndSplitUnit,
        PrepareAndFoldUnit,
        PrepareWithoutTargetUnit,
        BuildModelUnit,
        FitModelUnit,
        FitWithoutTargetUnit,
        ScoreClustersUnit,
        PrepareSeriesUnit,
        ApplyCutPreprocessingUnit,
        PrepareFutureUnit,
        ForecastFutureUnit,
        BuildForecasterUnit,
        BacktestForecasterUnit,
        ScoreForecastsUnit,
        FitFinalForecasterUnit,
        SaveForecastsUnit,
        SaveForecastsPlotUnit,
        ForecastHorizonUnit,
        FitModelOverFoldsUnit,
        FitModelOverNestedFoldsUnit,
        EvaluateModelUnit,
        EvaluateModelToArtifactUnit,
        SaveModelUnit,
        ApplyConverterUnit,
        FitConverterUnit,
        TransformDatasetUnit,
        SaveDatasetUnit,
        RunExplorationUnit,
        SaveExplorationUnit,
        LoadTrainedModelUnit,
        LoadTrainingDatasetUnit,
        BuildManualInputUnit,
        ApplySessionPreprocessingUnit,
        PredictUnit,
        SavePredictionUnit,
        LoadRunModelUnit,
        BuildGlobalExplainerUnit,
        BuildLocalExplainerUnit,
        PrepareExplanationDataUnit,
        GenerateGlobalExplanationUnit,
        GenerateLocalExplanationUnit,
        LoadUploadedDatasetUnit,
        LoadDatafileDatasetUnit,
        InferDatasetTypesUnit,
        ApplyDatasetSchemaUnit,
        ComputeDatasetMetadataUnit,
        SaveDatasetToPathUnit,
        StoreUploadedDocumentSourceUnit,
        StoreDatafileDocumentSourceUnit,
        ParseDocumentUnit,
        SaveDocumentToPathUnit,
        ApplyDocumentPipelineUnit,
        RAGJob,
        # Reports
        ConfusionMatrix,
        RocCurve,
        PrecisionRecallCurve,
        PerClassBreakdown,
        PredictedVsActual,
        ResidualPlot,
        ForecastVsActual,
        ForecastErrorByStep,
        ResidualsOverTime,
        ResidualAutocorrelation,
        ResidualHistogram,
        PerSegmentComparison,
        SegmentScoreDistribution,
        LengthComparison,
        # Explainers
        ContrastiveShap,
        DiceCounterfactual,
        GradCam,
        KernelShap,
        LimeText,
        NearestCounterfactual,
        OcclusionSaliency,
        PartialDependence,
        PermutationFeatureImportance,
        RegressionKernelShap,
        RegressionPartialDependence,
        RegressionPermutationFeatureImportance,
        TokenAblation,
        # Explorers
        DescribeExplorer,
        ScatterPlotExplorer,
        WordcloudExplorer,
        TextStatisticsExplorer,
        TopTermsExplorer,
        NamedEntitiesExplorer,
        BoxPlotExplorer,
        MultiColumnBoxPlotExplorer,
        CorrelationMatrixExplorer,
        CovarianceMatrixExplorer,
        DensityHeatmapExplorer,
        ECDFPlotExplorer,
        HistogramPlotExplorer,
        ScatterMatrixExplorer,
        TimeSeriesPlotExplorer,
        TimeIndexAuditExplorer,
        AutocorrelationExplorer,
        SeasonalDecompositionExplorer,
        ParallelCategoriesExplorer,
        ParallelCordinatesExplorer,
        ClusteringProfileExplorer,
        ClusteringScatterExplorer,
        ClusteringHeatmapExplorer,
        SilhouettePlotExplorer,
        ClusterDistributionExplorer,
        DendrogramExplorer,
        ClassOverlapExplorer,
        ViolinPlotExplorer,
        PieChartExplorer,
        FunnelChartExplorer,
        Scatter3DPlotExplorer,
        SurfacePlotExplorer,
        ContourPlotExplorer,
        TernaryPlotExplorer,
        TreemapExplorer,
        SunburstExplorer,
        SankeyDiagramExplorer,
        RadarChartExplorer,
        # Converters
        ColumnRemover,
        Clustering,
        NanRemover,
        CharacterReplacer,
        TextCleaner,
        RegexReplacer,
        DocumentItemFilter,
        TextSplitter,
        LanguageFilter,
        OCRConverter,
        SuryaOCRConverter,
        ImageCaptioningConverter,
        Summarizer,
        ColumnArithmetic,
        ColumnConcat,
        NumericExpansion,
        DateFeaturesConverter,
        DateRangeConverter,
        TimeResamplerConverter,
        TimeSeriesWindowConverter,
        TypeCast,
        FastICA,
        IncrementalPCA,
        PCA,
        TruncatedSVD,
        Binarizer,
        LabelEncoder,
        MaxAbsScaler,
        MinMaxScaler,
        Normalizer,
        OneHotEncoder,
        OrdinalEncoder,
        PolynomialFeatures,
        StandardScaler,
        ImageEmbeddingConverter,
        *TEXT_EMBEDDING_CONVERTERS,
        SAM3SegmentConverter,
        TFIDFConverter,
        TokenizerConverter,
        *TRANSLATION_CONVERTERS,
        BagOfWordsConverter,
        VarianceThreshold,
        SimpleImputer,
        MissingIndicator,
        KNNImputer,
        AdditiveChi2Sampler,
        RBFSampler,
        SkewedChi2Sampler,
        GenericUnivariateSelect,
        SelectPercentile,
        SelectKBest,
        SelectFpr,
        SelectFdr,
        SelectFwe,
        Nystroem,
        SMOTEConverter,
        SMOTEENNConverter,
        RandomUnderSamplerConverter,
        # Splitters
        HoldoutSplitter,
        TemporalHoldoutSplitter,
        RollingOriginSplitter,
        KFoldSplitter,
        StratifiedKFoldSplitter,
        StratifiedGroupKFoldSplitter,
        RepeatedStratifiedKFoldSplitter,
        GroupKFoldSplitter,
        LeaveOneOutSplitter,
        RepeatedKFoldSplitter,
        # Evaluation Strategies
        CrossValidationEvaluationStrategy,
        HoldoutEvaluationStrategy,
        FullDatasetEvaluationStrategy,
        ForecastingHoldoutEvaluationStrategy,
        ForecastingCrossValidationEvaluationStrategy,
        # Statistical tests
        AnovaTest,
        FriedmanTest,
        CorrectedPairedTTest,
        PairedTTest,
        WilcoxonSRTest,
        NemenyiTest,
        TukeyHSDTest,
        ShapiroTest,
        LeveneTest,
        BartlettTest,
        # Chunking Models
        CharacterChunkModel,
        RecursiveCharacterChunkModel,
        TokenChunkModel,
        # Encodings
        # Prompts
        DefaultRAGGenerationPrompt,
        CustomRAGGenerationPrompt,
        DefaultQARAGGenerationPrompt,
        # Query Transformation Prompts
        DefaultQueryRewritingPrompt,
        CustomQueryRewritingPrompt,
        DefaultQueryExpansionPrompt,
        CustomQueryExpansionPrompt,
        DefaultQueryDecompositionPrompt,
        CustomQueryDecompositionPrompt,
        # Agentic Retriever Prompts
        DefaultAgenticRetrieverPrompt,
        CustomAgenticRetrieverPrompt,
        # Agentic Reranker Prompts
        DefaultAgenticRerankerPrompt,
        CustomAgenticRerankerPrompt,
        # Similarity metrics
        CosineSimilarity,
        EuclideanSimilarity,
        ManhattanSimilarity,
        # Vector databases
        InMemoryVectorDatabase,
        FAISSFlatVectorDatabase,
        FAISSHNSWVectorDatabase,
        FAISSIVFVectorDatabase,
        # Retrievers
        BM25Retriever,
        TFIDFRetriever,
        DenseEmbeddingRetriever,
        SentenceTransformerCrossEncoderRetriever,
        MMRRerankerRetriever,
        SequentialRetriever,
        ParallelRetriever,
        AgenticSingleRetriever,
        AgenticEnsembleRetriever,
        AgenticRerankerRetriever,
        # Query Transformation
        LLMQueryRewriter,
        LLMQueryExpander,
        LLMQueryDecomposer,
    ]

    # Obtener plugins instalados
    try:
        installed_plugins = get_available_plugins()
        # A plugin is registered whole or not at all, as when it is installed:
        # one refused component leaves out every component of its plugin. The
        # plugin stays installed.
        refusals = plugin_refusals(installed_plugins)
        for reason in refusals.values():
            log.error("Plugin component not registered: %s", reason)
        installed_plugins = [
            plugin for plugin in installed_plugins if plugin not in refusals
        ]
        log.info(f"Se cargaron {len(installed_plugins)} plugins instalados")
    except Exception as e:
        log.error(f"Error al cargar plugins instalados: {str(e)}")
        installed_plugins = []

    return basic_components + installed_plugins
