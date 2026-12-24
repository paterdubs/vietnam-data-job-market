"""Fixed choices of the salary model, all made before any result was seen."""

SEED = 20261224
TEST_SHARE = 0.2
FOLDS = 5
# Fewer comparable technology salaries than this cannot be split, cross-validated and tested.
MIN_ROWS = 500

# Interval: 10th to 90th percentile.
LOW_QUANTILE = 0.1
HIGH_QUANTILE = 0.9
NOMINAL_COVERAGE = 0.8

# A more complex option replaces a simpler one only when its cross-validated MAE is this much lower.
BOOSTING_MARGIN = 0.02
OPTION_MARGIN = 0.01

# Gate for showing the model on the web, on the test set.
GATE_IMPROVEMENT = 0.1
GATE_COVERAGE = (0.75, 0.85)

BASELINE_MIN_CELL = 20
MIN_CONCLUSIVE = 30
BOOTSTRAP_REPLICATES = 2000
WITHIN_SHARE = 0.25

RIDGE_ALPHAS = (1.0, 3.0, 10.0)
BOOSTING_PARAMS = (
    {"max_leaf_nodes": 15, "learning_rate": 0.05, "max_iter": 200, "min_samples_leaf": 30},
    {"max_leaf_nodes": 31, "learning_rate": 0.05, "max_iter": 300, "min_samples_leaf": 20},
)
YEAR_MODES = ("none", "feature", "deflate")
# Non-technology salaries offered as extra training rows, a seeded sample to keep training short.
EXTRA_ROWS = 20_000

TFIDF_MIN_DF = 3
TFIDF_MAX_FEATURES = 20_000
SVD_COMPONENTS = 50

# Sensitivity analysis: rows with an implausibly low or very wide salary range.
LOW_SALARY_MILLION = 1.0
WIDE_RATIO = 20.0

UNKNOWN_BAND = "Không rõ"
UNKNOWN_PROVINCE = "unknown"
UNKNOWN_LEVEL = "Không rõ"

MODEL_FOLDER = "salary_model"
MODEL_FILE = "salary_model.joblib"
MODEL_META_FILE = "salary_model.json"
MODEL_FORMAT = 1
