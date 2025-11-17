"""Temperature profile visualization."""

from typing import Optional
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

from petro.core.model import BasinModel1D


class TemperaturePlot:
    """Temperature profile and heat flow visualization."""

    def __init__(self, model: BasinModel1D):
        """
        Initialize temperature plot.

        Parameters
        ----------
        model : BasinModel1D
            Basin model with calculated temperature history
        """
        self.model = model
        self.temp_history = model._temperature_history

        if self.temp_history is None:
            raise ValueError("Temperature history not calculated. Run model.calculate_temperature_history() first.")

    def plot_present_day_profile(
        self,
        figsize: tuple = (8, 10),
        show_lithology: bool = True,
    ) -> plt.Figure:
        """
        Plot present-day temperature-depth profile.

        Parameters
        ----------
        figsize : tuple
            Figure size
        show_lithology : bool
            Whether to show lithology column

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        profile = self.model.get_present_day_profile()
        depths = profile["depth"]
        temps = profile["temperature"]

        if show_lithology:
            fig = plt.figure(figsize=figsize)
            gs = GridSpec(1, 2, width_ratios=[3, 1], wspace=0.05)
            ax_temp = fig.add_subplot(gs[0])
            ax_litho = fig.add_subplot(gs[1], sharey=ax_temp)
        else:
            fig, ax_temp = plt.subplots(figsize=figsize)

        # Temperature profile
        ax_temp.plot(temps, depths, linewidth=2.5, color="red", marker="o", markersize=4, label="Temperature")
        ax_temp.invert_yaxis()
        ax_temp.set_xlabel("Temperature (°C)", fontsize=12, weight="bold")
        ax_temp.set_ylabel("Depth (m)", fontsize=12, weight="bold")
        ax_temp.set_title("Present-Day Temperature Profile", fontsize=14, weight="bold")
        ax_temp.grid(True, alpha=0.3)

        # Add geothermal gradient annotation
        if len(depths) > 1:
            gradient = (temps[-1] - temps[0]) / (depths[-1] / 1000.0)  # °C/km
            ax_temp.text(
                0.05,
                0.95,
                f"Avg. gradient: {gradient:.1f} °C/km",
                transform=ax_temp.transAxes,
                fontsize=10,
                verticalalignment="top",
                bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5),
            )

        if show_lithology:
            # Lithology column
            from petro.visualization.burial_plot import BurialHistoryPlot

            cumulative_depth = 0.0
            for layer in self.model.layer_stack.layers:
                litho_name = layer.lithology.name.lower().replace(" ", "_")
                color = BurialHistoryPlot.LITHOLOGY_COLORS.get(litho_name, "#CCCCCC")

                # Draw rectangle
                ax_litho.barh(
                    cumulative_depth + layer.thickness_present / 2,
                    1,
                    height=layer.thickness_present,
                    color=color,
                    edgecolor="black",
                    linewidth=0.5,
                )

                cumulative_depth += layer.thickness_present

            ax_litho.set_xlim(0, 1)
            ax_litho.set_xlabel("Lithology", fontsize=10)
            ax_litho.set_xticks([])
            ax_litho.set_yticklabels([])
            ax_litho.invert_yaxis()

        plt.tight_layout()
        return fig

    def plot_temperature_evolution(
        self,
        layer_names: Optional[list] = None,
        figsize: tuple = (12, 6),
    ) -> plt.Figure:
        """
        Plot temperature evolution through time for selected layers.

        Parameters
        ----------
        layer_names : list, optional
            List of layer names. If None, plots all source rocks.
        figsize : tuple
            Figure size

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        fig, ax = plt.subplots(figsize=figsize)

        time = self.temp_history["time"]
        all_layer_names = self.temp_history["layer_names"]

        # Determine which layers to plot
        if layer_names is None:
            # Plot source rocks by default
            indices = [
                i
                for i, layer in enumerate(self.model.layer_stack.layers)
                if layer.is_source_rock or layer.lithology.toc > 1.0
            ]
        else:
            indices = [i for i, name in enumerate(all_layer_names) if name in layer_names]

        # Color map
        colors = plt.cm.tab10(np.linspace(0, 1, len(indices)))

        for idx, color in zip(indices, colors):
            layer_name = all_layer_names[idx]
            temp_bottom = self.temp_history["temp_bottom"][idx]

            # Filter NaN
            valid_mask = ~np.isnan(temp_bottom)
            time_valid = time[valid_mask]
            temp_valid = temp_bottom[valid_mask]

            ax.plot(
                time_valid,
                temp_valid,
                linewidth=2,
                color=color,
                marker="o",
                markersize=4,
                label=layer_name,
            )

        ax.set_xlabel("Time (Ma)", fontsize=12, weight="bold")
        ax.set_ylabel("Temperature (°C)", fontsize=12, weight="bold")
        ax.set_title("Temperature Evolution", fontsize=14, weight="bold")
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best", fontsize=9)

        # Add maturity zones
        ax.axhspan(60, 120, alpha=0.1, color="yellow", label="Oil Window (~60-120°C)")
        ax.axhspan(120, 150, alpha=0.1, color="orange", label="Gas Window (~120-150°C)")

        plt.tight_layout()
        return fig

    def plot_heat_flow_history(
        self,
        figsize: tuple = (10, 6),
    ) -> plt.Figure:
        """
        Plot heat flow evolution through time.

        Parameters
        ----------
        figsize : tuple
            Figure size

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        fig, ax = plt.subplots(figsize=figsize)

        if self.model.heat_flow_history:
            ages = sorted(self.model.heat_flow_history.keys())
            heat_flows = [self.model.heat_flow_history[age] for age in ages]

            ax.plot(
                ages,
                heat_flows,
                linewidth=2.5,
                color="darkred",
                marker="s",
                markersize=8,
                label="Heat Flow",
            )
            ax.fill_between(ages, heat_flows, alpha=0.3, color="red")

        ax.set_xlabel("Time (Ma)", fontsize=12, weight="bold")
        ax.set_ylabel("Heat Flow (mW/m²)", fontsize=12, weight="bold")
        ax.set_title("Basal Heat Flow History", fontsize=14, weight="bold")
        ax.grid(True, alpha=0.3)
        ax.legend()

        plt.tight_layout()
        return fig

    def save(self, filename: str, plot_type: str = "profile", **kwargs):
        """
        Create and save temperature plot.

        Parameters
        ----------
        filename : str
            Output filename
        plot_type : str
            Type of plot: 'profile', 'evolution', or 'heat_flow'
        **kwargs
            Additional arguments
        """
        if plot_type == "profile":
            fig = self.plot_present_day_profile(**kwargs)
        elif plot_type == "evolution":
            fig = self.plot_temperature_evolution(**kwargs)
        elif plot_type == "heat_flow":
            fig = self.plot_heat_flow_history(**kwargs)
        else:
            raise ValueError(f"Unknown plot_type: {plot_type}")

        fig.savefig(filename, dpi=300, bbox_inches="tight")
        plt.close(fig)
