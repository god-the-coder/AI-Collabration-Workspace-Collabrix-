"""Intent classification and entity extraction package for Collabrix AI."""

from .classifier import IntentClassifier
from .schema import (
    INTENT_SOURCE_MAP,
    ExtractedEntities,
    IntentClassificationResult,
    QueryIntent,
    validate_classification_payload,
)

__all__ = [
    "ExtractedEntities",
    "INTENT_SOURCE_MAP",
    "IntentClassificationResult",
    "IntentClassifier",
    "QueryIntent",
    "validate_classification_payload",
]
