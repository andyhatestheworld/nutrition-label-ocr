"""Lupa: reads the nutrition table on a photo of a food label."""
from .parser import FIELDS
from .reader import Label, LabelReader

__all__ = ["FIELDS", "Label", "LabelReader"]
__version__ = "1.0.0"
