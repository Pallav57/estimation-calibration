"""Project configuration: paths, thresholds, and backend settings."""

from pathlib import Path

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent

# Data directories
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"

# Source directory
SRC = PROJECT_ROOT / "src"

# Default similarity thresholds
MIN_SIMILARITY = 0.25
MIN_TOP_SIMILARITY = 0.30

# Confidence thresholds
HIGH_SIMILARITY_THRESHOLD = 0.45
HIGH_NEIGHBOR_COUNT = 4
HIGH_SPREAD_THRESHOLD = 0.5  # (p75 - p25) / median

# Graph backend (default: networkx, can be neo4j)
GRAPH_BACKEND = "networkx"

# Estimation multiplier for baseline comparison
ESTIMATE_MULTIPLIER = 1.5
