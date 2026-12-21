---
title: "Module Guide: Models"
sidebar_label: Models
sidebar_position: 2
---

# Module Guide: Models

The Models module manages the complete ML experimentation cycle: defining tasks, training models, optimizing hyperparameters, evaluating results, generating predictions, and interpreting model behavior through explainability tools. Everything is organized around **Sessions**, self contained experiments that group models, metrics, predictions, and explainability results in one place.

---

## Core Concepts

### Tasks

A task defines the type of machine learning problem. It determines which models are available, which column types are valid as inputs and outputs, and which evaluation metrics are computed.

| Task                       | Input types                                                    | Output type                 | Use case                                       |
| -------------------------- | -------------------------------------------------------------- | --------------------------- | ---------------------------------------------- |
| **Tabular Classification** | Float, Integer, Categorical                                    | Categorical (1 column)      | Predict a category from structured data        |
| **Text Classification**    | Text                                                           | Categorical                 | Classify documents, reviews, messages          |
| **Image Classification**   | Image                                                          | Categorical                 | Assign a class to each image                   |
| **Regression**             | Float, Integer, Categorical                                    | Float or Integer (1 column) | Predict a continuous value                     |
| **Translation**            | Text                                                           | Text                        | Convert text between languages                 |
| **Clustering**             | Float, Integer                                                 | None (no target column)     | Group similar rows without labels              |
| **Forecasting**            | Time index (Date), series (Float or Integer), exogenous inputs | Future values of the series | Forecast a time series a number of steps ahead |

### Sessions

A session ties together a dataset, a task configuration (column roles, evaluation strategy, and optional preprocessing), and all the models trained within that context. Sessions are persistent, so closing dashAI and reopening it returns you to the same state.

The left sidebar organizes sessions by task type. Each session entry shows its name and the dataset it was created from. You can maintain multiple sessions for the same dataset and task to explore different column configurations or split strategies.

### Evaluation Strategy

The evaluation strategy decides how the data is divided to train and score the models of a session. The available strategies depend on the task:

| Strategy             | Tasks                                   | How it works                                                                                    |
| -------------------- | --------------------------------------- | ----------------------------------------------------------------------------------------------- |
| **Holdout**          | Classification, regression, translation | One split into training, validation, and test subsets                                           |
| **Cross-Validation** | Classification, regression, translation | Several training and validation pairs (folds), plus an optional test set                        |
| **Full Dataset**     | Clustering                              | The model is fitted and scored on every row                                                     |
| **Temporal Holdout** | Forecasting                             | One cut in time order: the model trains on the earliest rows and is scored on the later ones    |
| **Rolling Origin**   | Forecasting                             | The cut moves forward through the series, and the model is refitted with more history each time |

#### Holdout

A holdout split can be defined in three ways:

| Method                    | When to use                                                              |
| ------------------------- | ------------------------------------------------------------------------ |
| **Predefined**            | Dataset already contains train/test/validation structure from the source |
| **Random by proportion**  | Standard split using configurable ratios (default: 60/20/20)             |
| **Manual by row indices** | Full control over which rows go into each subset                         |

For random splits, three additional options refine the behavior:

- **Shuffle**: randomizes row order before splitting. Enabled by default. Disable only when row order is meaningful (e.g., time series).
- **Stratify**: preserves the class distribution of the output column in each split. Critical for imbalanced datasets where minority classes could be underrepresented in smaller splits.
- **Seed**: fixed random seed for reproducibility. Default is 42. Set a specific value when you need to compare models trained on identical splits.

#### Cross-Validation

Cross-validation divides the data into several **folds**: groups of rows of similar size. Each fold takes a turn as the validation set while the model trains on the others, so every row is used for validation once and the score does not depend on a single lucky or unlucky split. The available methods are K-Fold, Stratified K-Fold, Group K-Fold, Stratified Group K-Fold, Repeated K-Fold, Repeated Stratified K-Fold, and Leave-One-Out.

- **Test size**: a share of the rows is set aside as a test set before the folds are made. No fold and no hyperparameter search sees those rows, so they give an unbiased final score. Setting it to 0 uses every row in the folds, which leaves the run without test metrics and without data to explain.
- **Final model**: after scoring each fold, the model is fitted once more on all the rows the folds used. That is the model that is saved and used for predictions.
- **Fold metrics**: each run shows its metric for every fold, and the statistical tests compare runs using those values.
- **Nested cross-validation**: when a run optimizes hyperparameters, the same folds choose the parameters and report the score, so the score can be optimistic. The nested option runs a separate search inside each fold and scores the result on rows that search never saw, which gives a more honest estimate.

---

## Available Models---

## Available Models

### Tabular Classification (Scikit-learn)

| Model                            | Notes                                                                                                    |
| -------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `SVC`                            | Support Vector Classifier. Effective in high dimensional spaces. Kernel options: linear, rbf, polynomial |
| `LogisticRegression`             | Linear model for binary and multiclass classification. Fast and interpretable                            |
| `RandomForestClassifier`         | Ensemble of decision trees. Robust to overfitting, handles mixed feature types                           |
| `DecisionTreeClassifier`         | Single tree model. Fully interpretable, prone to overfitting without depth limits                        |
| `KNeighborsClassifier`           | Instance based learning using distance to k nearest neighbors                                            |
| `HistGradientBoostingClassifier` | Histogram based gradient boosting. Handles large datasets efficiently, supports native NA values         |
| `DummyClassifier`                | Baseline model using simple rules (most frequent, stratified, etc.). Use as a performance floor          |

### Regression (Scikit-learn)

| Model                    | Notes                                                               |
| ------------------------ | ------------------------------------------------------------------- |
| `LinearRegression`       | Ordinary least squares. Simple, fast, interpretable                 |
| `LinearSVR`              | Support Vector Regression with a linear kernel                      |
| `RidgeRegression`        | Linear regression with L2 regularization. Handles multicollinearity |
| `RandomForestRegression` | Ensemble regression. Handles nonlinear relationships                |
| `GradientBoostingR`      | Sequential ensemble. High accuracy, slower to train                 |
| `MLPRegression`          | Multilayer perceptron. Flexible nonlinear model                     |

### Text Classification (Hugging Face)

| Model                               | Notes                                                                                                   |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `DistilBertTransformer`             | Distilled BERT, a fast and accurate transformer for text classification. Requires GPU for practical use |
| `BagOfWordsTextClassificationModel` | Traditional sparse vector approach with a linear classifier. Fast, interpretable, CPU friendly          |

### Translation (Hugging Face)

| Model                   | Notes                                                                |
| ----------------------- | -------------------------------------------------------------------- |
| `OpusMtEnESTransformer` | English to Spanish translation using the Helsinki-NLP Opus-MT models |

### Image Classification (PyTorch)

| Model                     | Notes                                                                   |
| ------------------------- | ----------------------------------------------------------------------- |
| `ResNet18ImageClassifier` | ResNet-18 network, optionally starting from ImageNet pretrained weights |
| `CNNImageClassifier`      | Convolutional network trained from scratch                              |
| `MLPImageClassifier`      | Multilayer perceptron on the image pixels. A simple baseline            |

### Clustering (Scikit-learn)

| Model                     | Notes                                                        |
| ------------------------- | ------------------------------------------------------------ |
| `KMeansClustering`        | Groups rows around a chosen number of centers                |
| `DBSCANClustering`        | Finds dense regions of rows and marks isolated rows as noise |
| `AgglomerativeClustering` | Merges rows into clusters step by step, building a hierarchy |

### Forecasting

| Model                  | Notes                                                                 |
| ---------------------- | --------------------------------------------------------------------- |
| `NaiveForecaster`      | Repeats the last observed value. Use as a performance floor           |
| `ARIMA`                | Classical statistical model for series with trend and autocorrelation |
| `ExponentialSmoothing` | Weighted average of past values, with optional trend and seasonality  |

These tables show a selection. The [Component Reference](/components) lists every model with its parameters.

---

## Hyperparameter Configuration

Each model exposes its configurable hyperparameters in the **Add Model** modal. Parameters vary by algorithm, and every parameter has a **?** help icon with a description.

### Manual Configuration

Set a fixed value for each parameter. This is the default mode, suitable when you have prior knowledge about good values or want to test specific configurations.

### Hyperparameter Optimization

Each numeric parameter has an **Optimize** toggle. Enabling it tells dashAI to automatically search for the best value for that parameter instead of using the fixed value. You can enable optimization on any subset of parameters simultaneously.

Two optimizers are available:

| Optimizer             | Strategy                                                                                                                                         |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| **OptunaOptimizer**   | Bayesian optimization using Optuna, with the TPE sampler by default. Efficient, as it focuses trials on promising regions of the parameter space |
| **HyperOptOptimizer** | Tree structured Parzen Estimator (TPE) via HyperOpt. Similar strategy to Optuna                                                                  |

During optimization, dashAI records per trial metrics and generates visualization plots:

- **History plot**: metric value across all trials
- **Slice plot**: effect of individual parameters on the metric
- **Contour plot**: how pairs of parameters affect the metric (with two or more parameters)
- **Importance plot**: which parameters have the most influence on the result

---

## Training and Status

Each model in a session has a status that reflects its current state:

| Status          | Meaning                                    |
| --------------- | ------------------------------------------ |
| **Not Started** | Model has been added but never trained     |
| **Delivered**   | Model has been queued for training         |
| **Started**     | Training is in progress                    |
| **Finished**    | Training completed successfully            |
| **Error**       | Training failed; review parameters or data |
| **Cancelled**   | Training was cancelled before it finished  |

Action buttons per model:

- **TRAIN / RE-TRAIN**: start or restart training. Retraining overwrites the previous run's results.
- **EDIT**: modify the model name or hyperparameters before retraining.
- **RUN ALL**: queues all untrained models in the session for sequential execution.

Training runs as a background job tracked in the **Job Queue** (bottom right of the screen). You can monitor progress and see error details there.

---

## Evaluation Metrics

Metrics are shown in the **LIVE METRICS** tab of each model card, split across three subtabs: Training, Validation, and Test.

### Classification Metrics

| Metric                               | What it measures                                                                     |
| ------------------------------------ | ------------------------------------------------------------------------------------ |
| **Accuracy**                         | Proportion of correct predictions overall                                            |
| **F1**                               | Harmonic mean of Precision and Recall. Better than Accuracy for imbalanced classes   |
| **Precision**                        | Of all predicted positives, how many were actually positive                          |
| **Recall**                           | Of all actual positives, how many were correctly predicted                           |
| **ROCAUC**                           | Area under the ROC curve. Measures separability across all classification thresholds |
| **LogLoss**                          | Penalizes confident wrong predictions. Lower is better                               |
| **HammingDistance**                  | Fraction of labels that are incorrectly predicted                                    |
| **CohenKappa**                       | Agreement between predictions and true labels, correcting for chance                 |
| **Balanced Accuracy**                | Average of the recall of each class. Not inflated by a majority class                |
| **Matthews Correlation Coefficient** | Correlation between predictions and true labels. Robust to class imbalance           |

These metrics apply to tabular, text, and image classification.

### Regression Metrics

| Metric                    | What it measures                                                             |
| ------------------------- | ---------------------------------------------------------------------------- |
| **RMSE**                  | Root Mean Squared Error, penalizes large errors more than MAE                |
| **MAE**                   | Mean Absolute Error, the average magnitude of errors                         |
| **MSE**                   | Mean Squared Error, the square of RMSE                                       |
| **R²**                    | Share of the variance of the target explained by the model                   |
| **Explained Variance**    | Similar to R², but ignores a constant bias in the predictions                |
| **Median Absolute Error** | Median magnitude of errors. Not affected by a few large errors               |
| **MAPE**                  | Mean Absolute Percentage Error, the average error relative to the true value |
| **SMAPE**                 | Symmetric MAPE, which stays defined when true values are close to zero       |

### Translation Metrics

| Metric   | What it measures                                                 |
| -------- | ---------------------------------------------------------------- |
| **BLEU** | N-gram overlap between generated and reference translations      |
| **TER**  | Translation Edit Rate, edits needed to match reference           |
| **chrF** | Character n-gram overlap. Less sensitive to word forms than BLEU |

### Clustering Metrics

Clustering has no true labels, so these metrics measure how compact and separated the clusters are:

| Metric                      | What it measures                                                                         |
| --------------------------- | ---------------------------------------------------------------------------------------- |
| **Silhouette Score**        | How close each row is to its own cluster compared to the nearest other. Higher is better |
| **Davies-Bouldin Index**    | Average similarity between each cluster and its most similar one. Lower is better        |
| **Calinski-Harabasz Index** | Ratio of the spread between clusters to the spread within them. Higher is better         |

### Forecasting Metrics

Forecasting uses MAE, RMSE, MAPE, and SMAPE, plus:

| Metric                | What it measures                                                                |
| --------------------- | ------------------------------------------------------------------------------- |
| **MASE**              | Error relative to a seasonal naive forecast. Below 1 beats that simple forecast |
| **Interval Coverage** | Share of true values that fall inside the forecast's prediction interval        |

---

## Model Comparison

The **Model Comparison** panel at the top of every session provides a unified view of all models and their performance.

### Table View

All models in the session appear as rows with their metric values side by side. Switch between **TRAINING**, **VALIDATION**, and **TEST** splits using the buttons at the top. Models that haven't been trained show `-` in metric columns.

Always evaluate final model selection on the **TEST** split, because training and validation metrics may not reflect true generalization performance.

### Charts View

Two chart types support visual comparison:

**Bar chart**: groups metrics on the x-axis with one bar per model per metric. Best for comparing models on a single metric at a glance.

**Radar chart**: each axis is a metric; each model is a polygon. A larger, more regular polygon indicates consistently strong performance across all metrics. Irregular polygons reveal trade offs. A model strong on Accuracy but weak on Recall, for example, creates a visibly uneven shape.

The **Metrics** panel lets you select which metrics appear in the chart. Use **ALL** / **NONE** to toggle quickly.

---

## Predictions

After training, each model can generate predictions in two modes, accessed from the **PREDICTIONS** tab of the model card.

### Dataset Predictions

Run the model against an entire dataset loaded in dashAI. Useful for batch scoring, such as applying the model to a validation set, a holdout set, or new incoming data.

The modal shows a preview of the selected dataset with its input columns and target column highlighted, so you can verify compatibility before submitting. Results are available as an inline preview (first 100 rows) and as a full CSV download.

### Manual Predictions

Enter one or more rows of data directly, with no file needed. Categorical columns appear as dropdowns with valid values; numerical columns are free text. Multiple rows can be added with **Add Row**.

This mode is particularly useful for:

- Demonstrating model behavior on specific examples
- Testing edge cases and boundary conditions
- Classroom or presentation contexts where you want to show how individual inputs affect predictions

---

## Explainability

The **EXPLAINABILITY** tab of each trained model provides tools for understanding model decisions. Two types are available.

### Global Explainers

Analyze model behavior across the entire dataset: which features matter most overall, and how they relate to model output.

| Explainer                          | Tasks                              | What it produces                                                                          |
| ---------------------------------- | ---------------------------------- | ----------------------------------------------------------------------------------------- |
| **Permutation Feature Importance** | Tabular classification, regression | Ranks features by how much model performance drops when each feature is randomly shuffled |
| **Partial Dependence**             | Tabular classification, regression | Shows how the prediction changes on average as one feature sweeps through its range       |

### Local Explainers

Analyze model behavior for a specific prediction: why did the model produce this output for this particular input.

| Explainer                  | Tasks                                        | What it produces                                                                      |
| -------------------------- | -------------------------------------------- | ------------------------------------------------------------------------------------- |
| **Kernel SHAP**            | Tabular classification, regression           | SHAP values for each feature, quantifying its contribution to one specific prediction |
| **Contrastive SHAP**       | Tabular classification                       | Why the model predicted one class rather than another                                 |
| **Nearest Counterfactual** | Tabular classification                       | The closest real examples that the model classifies differently                       |
| **DiCE Counterfactuals**   | Tabular classification (Scikit-learn models) | Synthetic examples with minimal changes that flip the prediction to a chosen class    |
| **LIME (text)**            | Text classification                          | The contribution of each word, estimated with a simple local model                    |
| **Token Ablation**         | Text classification                          | The drop in the predicted class probability when each word is removed                 |
| **Occlusion Saliency**     | Image classification                         | The image regions whose occlusion lowers the predicted class probability the most     |
| **Grad-CAM**               | Image classification (convolutional models)  | The image regions that most influenced the prediction, from the network's gradients   |

Local explainers help identify unexpected behavior on specific instances, which is valuable both for debugging models and for explaining individual decisions to stakeholders.

---

## Tips

- Always include a **DummyClassifier** (or equivalent baseline) in every session. Any model that doesn't outperform the dummy needs further tuning.
- Enable **Stratify** whenever your target column has class imbalance, because it prevents splits where the minority class is absent or underrepresented in validation or test.
- Use a fixed **Seed** across sessions when comparing approaches, since identical splits eliminate data variability as a confounding factor.
- The **TEST** split metrics are the authoritative measure of generalization. Good training metrics with poor test metrics indicate overfitting.
- Run **Permutation Feature Importance** before finalizing a model. It often reveals that some input columns add noise rather than signal and can be removed to simplify the model.
- When using **DistilBertTransformer** for text classification, ensure your raw text columns are passed directly. Do not apply TF-IDF or BagOfWords converters beforehand, as the transformer handles its own tokenization.
