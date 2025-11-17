"""Tests for lithology module."""

import pytest
import numpy as np
from petro.core.lithology import Lithology, LithologyDatabase


class TestLithology:
    """Test Lithology class."""

    def test_lithology_creation(self):
        """Test creating a lithology."""
        litho = Lithology(
            name="Test Sandstone",
            density_grain=2650.0,
            porosity_surface=0.45,
            porosity_depth=0.27,
            thermal_conductivity=3.5,
        )
        assert litho.name == "Test Sandstone"
        assert litho.density_grain == 2650.0

    def test_porosity_at_depth(self):
        """Test porosity calculation at depth."""
        litho = Lithology(
            name="Sandstone",
            density_grain=2650.0,
            porosity_surface=0.49,
            porosity_depth=0.27,
        )

        # Surface porosity
        phi_surface = litho.porosity_at_depth(0.0)
        assert np.isclose(phi_surface, 0.49)

        # At 1 km depth
        phi_1km = litho.porosity_at_depth(1.0)
        expected = 0.49 * np.exp(-0.27 * 1.0)
        assert np.isclose(phi_1km, expected)

    def test_bulk_density(self):
        """Test bulk density calculation."""
        litho = Lithology(
            name="Sandstone",
            density_grain=2650.0,
            porosity_surface=0.49,
        )

        porosity = 0.30
        bulk_density = litho.density_bulk(porosity, fluid_density=1000.0)

        expected = 0.30 * 1000.0 + 0.70 * 2650.0
        assert np.isclose(bulk_density, expected)


class TestLithologyDatabase:
    """Test LithologyDatabase class."""

    def test_get_standard_lithologies(self):
        """Test getting standard lithologies."""
        lithos = LithologyDatabase.get_standard_lithologies()
        assert "sandstone" in lithos
        assert "shale" in lithos
        assert "limestone" in lithos

    def test_get_lithology(self):
        """Test getting lithology by name."""
        litho = LithologyDatabase.get("sandstone")
        assert litho.name == "Sandstone"
        assert litho.density_grain > 0

    def test_get_nonexistent_lithology(self):
        """Test getting non-existent lithology."""
        with pytest.raises(KeyError):
            LithologyDatabase.get("nonexistent")

    def test_list_available(self):
        """Test listing available lithologies."""
        available = LithologyDatabase.list_available()
        assert len(available) > 0
        assert "sandstone" in available
