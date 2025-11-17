"""Burial history visualization."""

from typing import Dict, Optional, List
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.collections import PatchCollection
import matplotlib.colors as mcolors

from petro.core.model import BasinModel1D


class BurialHistoryPlot:
    """
    Create burial history (Geohistory) diagrams.

    Classic "fence diagram" showing burial depth vs. geological time.
    """

    # Standard lithology colors
    LITHOLOGY_COLORS = {
        "sandstone": "#FFD966",  # Yellow
        "shale": "#A6A6A6",  # Gray
        "limestone": "#87CEEB",  # Sky blue
        "dolomite": "#4682B4",  # Steel blue
        "salt": "#FFB6C1",  # Light pink
        "coal": "#2F4F4F",  # Dark slate gray
        "source rock": "#654321",  # Dark brown
        "source_rock": "#654321",
        "basement": "#8B4513",  # Saddle brown
    }

    def __init__(self, model: BasinModel1D):
        """
        Initialize burial history plot.

        Parameters
        ----------
        model : BasinModel1D
            Basin model with calculated burial history
        """
        self.model = model
        self.burial_history = model._burial_history

        if self.burial_history is None:
            raise ValueError("Burial history not calculated. Run model.calculate_burial_history() first.")

    def plot(
        self,
        figsize: tuple = (12, 8),
        layer_names: Optional[List[str]] = None,
        show_present_seafloor: bool = True,
        title: Optional[str] = None,
    ) -> plt.Figure:
        """
        Create burial history plot.

        Parameters
        ----------
        figsize : tuple
            Figure size (width, height)
        layer_names : list, optional
            List of layer names to plot. If None, plots all.
        show_present_seafloor : bool
            Whether to show present-day seafloor
        title : str, optional
            Plot title

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        fig, ax = plt.subplots(figsize=figsize)

        time = self.burial_history["time"]
        depth_top = self.burial_history["depth_top"]
        depth_bottom = self.burial_history["depth_bottom"]
        all_layer_names = self.burial_history["layer_names"]

        # Determine which layers to plot
        if layer_names is None:
            indices = range(len(all_layer_names))
        else:
            indices = [
                i for i, name in enumerate(all_layer_names) if name in layer_names
            ]

        # Plot each layer
        for idx in indices:
            layer_name = all_layer_names[idx]
            layer = self.model.layer_stack.layers[idx]

            # Get color for this lithology
            litho_name = layer.lithology.name.lower().replace(" ", "_")
            color = self.LITHOLOGY_COLORS.get(litho_name, "#CCCCCC")

            # Filter out NaN values
            valid_mask = ~np.isnan(depth_bottom[idx])
            time_valid = time[valid_mask]
            top_valid = depth_top[idx][valid_mask]
            bottom_valid = depth_bottom[idx][valid_mask]

            if len(time_valid) == 0:
                continue

            # Create polygon for layer
            vertices = []
            # Bottom boundary (right to left)
            for t, d in zip(time_valid[::-1], bottom_valid[::-1]):
                vertices.append([t, d])
            # Top boundary (left to right)
            for t, d in zip(time_valid, top_valid):
                vertices.append([t, d])

            polygon = Polygon(vertices, closed=True, facecolor=color, edgecolor="black", linewidth=0.5, alpha=0.8)
            ax.add_patch(polygon)

            # Add layer name annotation
            # Find middle time where layer exists
            mid_idx = len(time_valid) // 2
            mid_time = time_valid[mid_idx]
            mid_depth = (top_valid[mid_idx] + bottom_valid[mid_idx]) / 2
            ax.text(
                mid_time,
                mid_depth,
                layer_name,
                ha="center",
                va="center",
                fontsize=8,
                weight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.7),
            )

        # Present-day seafloor/surface
        if show_present_seafloor and self.model.water_depth > 0:
            ax.axhline(
                y=0,
                color="blue",
                linestyle="--",
                linewidth=2,
                label="Present sea level",
            )

        # Formatting
        ax.invert_yaxis()  # Depth increases downward
        ax.set_xlabel("Time (Ma)", fontsize=12, weight="bold")
        ax.set_ylabel("Depth (m)", fontsize=12, weight="bold")

        if title is None:
            title = f"Burial History - {self.model.name}"
        ax.set_title(title, fontsize=14, weight="bold")

        ax.grid(True, alpha=0.3)
        ax.legend()

        plt.tight_layout()
        return fig

    def plot_individual_layer(
        self,
        layer_name: str,
        figsize: tuple = (10, 6),
        show_temperature: bool = False,
    ) -> plt.Figure:
        """
        Plot burial curve for a single layer.

        Parameters
        ----------
        layer_name : str
            Name of layer to plot
        figsize : tuple
            Figure size
        show_temperature : bool
            Whether to overlay temperature history

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        # Find layer index
        layer_idx = None
        for i, name in enumerate(self.burial_history["layer_names"]):
            if name == layer_name:
                layer_idx = i
                break

        if layer_idx is None:
            raise ValueError(f"Layer '{layer_name}' not found")

        time = self.burial_history["time"]
        depth = self.burial_history["depth_bottom"][layer_idx]

        # Filter NaN
        valid_mask = ~np.isnan(depth)
        time_valid = time[valid_mask]
        depth_valid = depth[valid_mask]

        if show_temperature and self.model._temperature_history is not None:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)

            # Burial curve
            ax1.plot(time_valid, depth_valid, linewidth=2, color="blue")
            ax1.invert_yaxis()
            ax1.set_xlabel("Time (Ma)", fontsize=12)
            ax1.set_ylabel("Burial Depth (m)", fontsize=12)
            ax1.set_title(f"Burial History - {layer_name}", fontsize=13, weight="bold")
            ax1.grid(True, alpha=0.3)

            # Temperature history
            temp_bottom = self.model._temperature_history["temp_bottom"][layer_idx]
            temp_valid = temp_bottom[valid_mask]

            ax2.plot(time_valid, temp_valid, linewidth=2, color="red")
            ax2.set_xlabel("Time (Ma)", fontsize=12)
            ax2.set_ylabel("Temperature (°C)", fontsize=12)
            ax2.set_title(f"Temperature History - {layer_name}", fontsize=13, weight="bold")
            ax2.grid(True, alpha=0.3)
        else:
            fig, ax1 = plt.subplots(figsize=figsize)

            ax1.plot(time_valid, depth_valid, linewidth=2, color="blue", marker="o", markersize=4)
            ax1.invert_yaxis()
            ax1.set_xlabel("Time (Ma)", fontsize=12, weight="bold")
            ax1.set_ylabel("Burial Depth (m)", fontsize=12, weight="bold")
            ax1.set_title(f"Burial History - {layer_name}", fontsize=14, weight="bold")
            ax1.grid(True, alpha=0.3)

        plt.tight_layout()
        return fig

    def save(self, filename: str, **kwargs):
        """
        Create and save burial history plot.

        Parameters
        ----------
        filename : str
            Output filename
        **kwargs
            Additional arguments passed to plot()
        """
        fig = self.plot(**kwargs)
        fig.savefig(filename, dpi=300, bbox_inches="tight")
        plt.close(fig)
