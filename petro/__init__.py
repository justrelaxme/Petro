"""
Petro - Advanced Basin Modeling System
========================================

A comprehensive basin modeling system for 1D-3D thermal history reconstruction,
hydrocarbon generation, and migration modeling.

Similar to PetroMod/ThemisFlow functionality.
"""

__version__ = "0.1.0"
__author__ = "Petro Team"

from loguru import logger
import sys

# Configure logger
logger.remove()
logger.add(
    sys.stderr,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO",
)

# Core exports
from petro.core.units import Units
from petro.core.lithology import Lithology, LithologyDatabase
from petro.core.layers import Layer, LayerStack
from petro.core.model import BasinModel1D

__all__ = [
    "__version__",
    "Units",
    "Lithology",
    "LithologyDatabase",
    "Layer",
    "LayerStack",
    "BasinModel1D",
]
