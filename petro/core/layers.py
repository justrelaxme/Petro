"""Geological layers and layer stacks for basin modeling."""

from typing import List, Optional, Dict, Any
import numpy as np
from pydantic import BaseModel, Field, field_validator
from petro.core.lithology import Lithology, LithologyDatabase


class Layer(BaseModel):
    """
    Geological layer for basin modeling.

    Attributes
    ----------
    name : str
        Layer name
    age_top : float
        Age of top surface (Ma)
    age_bottom : float
        Age of bottom surface (Ma)
    thickness_present : float
        Present-day thickness (m)
    thickness_deposited : float
        Deposited (decompacted) thickness (m)
    lithology : Lithology
        Lithology object
    is_source_rock : bool
        Whether this is a source rock
    erosion_event : bool
        Whether there was erosion after deposition
    """

    model_config = {"arbitrary_types_allowed": True}

    name: str = Field(..., description="Layer name")
    age_top: float = Field(..., ge=0.0, description="Age of top surface (Ma)")
    age_bottom: float = Field(..., ge=0.0, description="Age of bottom surface (Ma)")
    thickness_present: float = Field(..., gt=0.0, description="Present-day thickness (m)")
    thickness_deposited: Optional[float] = Field(
        None, description="Deposited thickness (m)"
    )
    lithology: Lithology = Field(..., description="Lithology")
    is_source_rock: bool = Field(False, description="Is source rock")
    erosion_event: bool = Field(False, description="Erosion after deposition")

    @field_validator("age_top", "age_bottom")
    @classmethod
    def validate_age(cls, v):
        """Validate age is non-negative."""
        if v < 0:
            raise ValueError("Age must be non-negative")
        return v

    def model_post_init(self, __context: Any) -> None:
        """Post-initialization validation."""
        if self.age_top >= self.age_bottom:
            raise ValueError(
                f"age_top ({self.age_top}) must be less than age_bottom ({self.age_bottom})"
            )
        if self.thickness_deposited is None:
            self.thickness_deposited = self.thickness_present

    @property
    def duration(self) -> float:
        """Layer deposition duration (Ma)."""
        return self.age_bottom - self.age_top

    @property
    def deposition_rate(self) -> float:
        """Average deposition rate (m/Ma)."""
        return self.thickness_deposited / self.duration if self.duration > 0 else 0.0

    def __repr__(self) -> str:
        return (
            f"Layer(name='{self.name}', "
            f"age={self.age_top:.1f}-{self.age_bottom:.1f} Ma, "
            f"thickness={self.thickness_present:.1f} m, "
            f"lithology='{self.lithology.name}')"
        )


class LayerStack(BaseModel):
    """
    Stack of geological layers representing a stratigraphic column.

    Attributes
    ----------
    layers : List[Layer]
        List of layers from top (youngest) to bottom (oldest)
    name : str
        Name of the layer stack
    """

    model_config = {"arbitrary_types_allowed": True}

    layers: List[Layer] = Field(default_factory=list, description="List of layers")
    name: str = Field("LayerStack", description="Name")

    def add_layer(self, layer: Layer) -> None:
        """
        Add a layer to the stack.

        Parameters
        ----------
        layer : Layer
            Layer to add
        """
        self.layers.append(layer)
        self._sort_layers()

    def _sort_layers(self) -> None:
        """Sort layers by age (youngest to oldest)."""
        self.layers.sort(key=lambda x: x.age_top)

    def get_layer_by_name(self, name: str) -> Optional[Layer]:
        """
        Get layer by name.

        Parameters
        ----------
        name : str
            Layer name

        Returns
        -------
        layer : Layer or None
            Layer object or None if not found
        """
        for layer in self.layers:
            if layer.name == name:
                return layer
        return None

    def get_layers_at_age(self, age_ma: float) -> List[Layer]:
        """
        Get all layers that existed at a given age.

        Parameters
        ----------
        age_ma : float
            Age in Ma

        Returns
        -------
        layers : List[Layer]
            List of layers existing at that age
        """
        return [
            layer
            for layer in self.layers
            if layer.age_bottom >= age_ma >= layer.age_top
        ]

    @property
    def total_thickness(self) -> float:
        """Total present-day thickness of all layers (m)."""
        return sum(layer.thickness_present for layer in self.layers)

    @property
    def age_range(self) -> tuple[float, float]:
        """Age range of the stack (min_age, max_age) in Ma."""
        if not self.layers:
            return (0.0, 0.0)
        return (
            min(layer.age_top for layer in self.layers),
            max(layer.age_bottom for layer in self.layers),
        )

    @property
    def num_layers(self) -> int:
        """Number of layers in the stack."""
        return len(self.layers)

    def get_depth_profile(self, num_points: int = 100) -> tuple[np.ndarray, np.ndarray]:
        """
        Get depth profile with layer boundaries.

        Parameters
        ----------
        num_points : int
            Number of points in the profile

        Returns
        -------
        depths : ndarray
            Depth array (m)
        layer_indices : ndarray
            Layer index for each depth point
        """
        if not self.layers:
            return np.array([]), np.array([])

        depths = np.linspace(0, self.total_thickness, num_points)
        layer_indices = np.zeros_like(depths, dtype=int)

        cumulative_depth = 0.0
        for i, layer in enumerate(self.layers):
            mask = (depths >= cumulative_depth) & (
                depths < cumulative_depth + layer.thickness_present
            )
            layer_indices[mask] = i
            cumulative_depth += layer.thickness_present

        return depths, layer_indices

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "layers": [
                {
                    "name": layer.name,
                    "age_top": layer.age_top,
                    "age_bottom": layer.age_bottom,
                    "thickness_present": layer.thickness_present,
                    "thickness_deposited": layer.thickness_deposited,
                    "lithology_name": layer.lithology.name,
                    "is_source_rock": layer.is_source_rock,
                    "erosion_event": layer.erosion_event,
                }
                for layer in self.layers
            ],
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "LayerStack":
        """
        Create LayerStack from dictionary.

        Parameters
        ----------
        data : dict
            Dictionary with layer stack data

        Returns
        -------
        stack : LayerStack
            Layer stack object
        """
        litho_db = LithologyDatabase()
        layers = []

        for layer_data in data["layers"]:
            # Get lithology from database or create custom
            try:
                lithology = litho_db.get(layer_data["lithology_name"])
            except KeyError:
                # Use default sandstone if not found
                lithology = litho_db.get("sandstone")

            layer = Layer(
                name=layer_data["name"],
                age_top=layer_data["age_top"],
                age_bottom=layer_data["age_bottom"],
                thickness_present=layer_data["thickness_present"],
                thickness_deposited=layer_data.get("thickness_deposited"),
                lithology=lithology,
                is_source_rock=layer_data.get("is_source_rock", False),
                erosion_event=layer_data.get("erosion_event", False),
            )
            layers.append(layer)

        return cls(name=data.get("name", "LayerStack"), layers=layers)

    def __repr__(self) -> str:
        return (
            f"LayerStack(name='{self.name}', "
            f"num_layers={self.num_layers}, "
            f"total_thickness={self.total_thickness:.1f} m, "
            f"age_range={self.age_range[0]:.1f}-{self.age_range[1]:.1f} Ma)"
        )
