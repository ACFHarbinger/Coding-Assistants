"""GPU-free synthetic benchmark harness for the stitcher and extractor.

The generator and the gate thresholds in this package are a first cut.
Issue #137 assigns the gates to Mistral and the generator to Gemini 2.
Owner ratings and the frozen evaluation clips are not stored here.
"""

from .cases import SCHEMA_CASE, SCHEMA_EXTRACTOR, SCHEMA_STITCH
from .frozen import FROZEN_ENV
from .generator import CASE_IDS

__all__ = [
    "CASE_IDS",
    "FROZEN_ENV",
    "SCHEMA_CASE",
    "SCHEMA_EXTRACTOR",
    "SCHEMA_STITCH",
]

__version__ = "0.1.0"
