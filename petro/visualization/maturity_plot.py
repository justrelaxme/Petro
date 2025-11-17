"""Maturity visualization plots."""

from typing import Optional
import numpy as np
import matplotlib.pyplot as plt

from petro.maturity.vitrinite import calculate_maturity_stage


class MaturityPlot:
    """Visualization for organic matter maturity."""

    # Maturity zone colors
    MATURITY_COLORS = {
        "immature": "#90EE90",  # Light green
        "early_mature": "#FFFF99",  # Light yellow
        "peak_oil": "#FFD700",  # Gold
        "late_mature": "#FFA500",  # Orange
        "gas": "#FF6347",  # Tomato
        "post_mature": "#8B4513",  # Saddle brown
    }

    @staticmethod
    def plot_ro_profile(
        depths: np.ndarray,
        ro_values: np.ndarray,
        figsize: tuple = (8, 10),
        title: str = "Vitrinite Reflectance Profile",
    ) -> plt.Figure:
        """
        Plot vitrinite reflectance vs. depth.

        Parameters
        ----------
        depths : ndarray
            Depth array (m)
        ro_values : ndarray
            Vitrinite reflectance values (%)
        figsize : tuple
            Figure size
        title : str
            Plot title

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        fig, ax = plt.subplots(figsize=figsize)

        # Main Ro profile
        ax.plot(
            ro_values,
            depths,
            linewidth=2.5,
            color="darkgreen",
            marker="o",
            markersize=5,
            label="Calculated Ro",
        )

        # Maturity zones
        depth_min, depth_max = depths.min(), depths.max()

        # Immature
        ax.axvspan(0, 0.5, alpha=0.2, color=MaturityPlot.MATURITY_COLORS["immature"], label="Immature")

        # Oil window
        ax.axvspan(
            0.5,
            0.6,
            alpha=0.2,
            color=MaturityPlot.MATURITY_COLORS["early_mature"],
            label="Early Mature",
        )
        ax.axvspan(
            0.6, 1.0, alpha=0.2, color=MaturityPlot.MATURITY_COLORS["peak_oil"], label="Peak Oil"
        )
        ax.axvspan(
            1.0, 1.3, alpha=0.2, color=MaturityPlot.MATURITY_COLORS["late_mature"], label="Late Mature"
        )

        # Gas window
        ax.axvspan(1.3, 2.0, alpha=0.2, color=MaturityPlot.MATURITY_COLORS["gas"], label="Gas Window")

        # Post-mature
        ax.axvspan(
            2.0,
            max(3.0, ro_values.max()),
            alpha=0.2,
            color=MaturityPlot.MATURITY_COLORS["post_mature"],
            label="Post-Mature",
        )

        ax.invert_yaxis()
        ax.set_xlabel("Vitrinite Reflectance Ro (%)", fontsize=12, weight="bold")
        ax.set_ylabel("Depth (m)", fontsize=12, weight="bold")
        ax.set_title(title, fontsize=14, weight="bold")
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best", fontsize=8, ncol=2)

        # Set x-axis to log scale if Ro > 2
        if ro_values.max() > 2.0:
            ax.set_xscale("log")

        plt.tight_layout()
        return fig

    @staticmethod
    def plot_ro_vs_temperature(
        temperatures: np.ndarray,
        ro_values: np.ndarray,
        figsize: tuple = (10, 6),
    ) -> plt.Figure:
        """
        Plot Ro vs. maximum temperature.

        Parameters
        ----------
        temperatures : ndarray
            Maximum temperature array (°C)
        ro_values : ndarray
            Vitrinite reflectance values (%)
        figsize : tuple
            Figure size

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        fig, ax = plt.subplots(figsize=figsize)

        # Scatter plot
        ax.scatter(
            temperatures,
            ro_values,
            c=ro_values,
            cmap="hot",
            s=50,
            edgecolors="black",
            linewidth=0.5,
            alpha=0.7,
        )

        # Add trendline
        if len(temperatures) > 2:
            z = np.polyfit(temperatures, np.log(ro_values + 0.01), 2)
            p = np.poly1d(z)
            temp_fit = np.linspace(temperatures.min(), temperatures.max(), 100)
            ro_fit = np.exp(p(temp_fit)) - 0.01
            ax.plot(temp_fit, ro_fit, "r--", linewidth=2, label="Trend", alpha=0.7)

        ax.set_xlabel("Maximum Temperature (°C)", fontsize=12, weight="bold")
        ax.set_ylabel("Vitrinite Reflectance Ro (%)", fontsize=12, weight="bold")
        ax.set_title("Maturity vs. Temperature", fontsize=14, weight="bold")
        ax.set_yscale("log")
        ax.grid(True, alpha=0.3, which="both")
        ax.legend()

        plt.tight_layout()
        return fig

    @staticmethod
    def plot_transformation_ratio_profile(
        depths: np.ndarray,
        tr_values: np.ndarray,
        layer_name: str = "Source Rock",
        figsize: tuple = (8, 10),
    ) -> plt.Figure:
        """
        Plot transformation ratio (TR) profile.

        Parameters
        ----------
        depths : ndarray
            Depth array (m)
        tr_values : ndarray
            Transformation ratio values (0-1)
        layer_name : str
            Source rock layer name
        figsize : tuple
            Figure size

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        fig, ax = plt.subplots(figsize=figsize)

        # TR profile
        ax.plot(
            tr_values * 100,  # Convert to percent
            depths,
            linewidth=2.5,
            color="purple",
            marker="o",
            markersize=5,
        )

        # Fill area
        ax.fill_betweenx(
            depths,
            0,
            tr_values * 100,
            alpha=0.3,
            color="purple",
            label="Transformed",
        )

        # Maturity stages
        ax.axvline(10, color="green", linestyle="--", alpha=0.5, label="Early generation (10%)")
        ax.axvline(50, color="orange", linestyle="--", alpha=0.5, label="Peak generation (50%)")
        ax.axvline(90, color="red", linestyle="--", alpha=0.5, label="Late generation (90%)")

        ax.invert_yaxis()
        ax.set_xlabel("Transformation Ratio (%)", fontsize=12, weight="bold")
        ax.set_ylabel("Depth (m)", fontsize=12, weight="bold")
        ax.set_title(f"Hydrocarbon Generation - {layer_name}", fontsize=14, weight="bold")
        ax.set_xlim(0, 100)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best")

        plt.tight_layout()
        return fig

    @staticmethod
    def plot_maturity_evolution(
        time: np.ndarray,
        ro_history: np.ndarray,
        tr_history: Optional[np.ndarray] = None,
        layer_name: str = "Source Rock",
        figsize: tuple = (12, 5),
    ) -> plt.Figure:
        """
        Plot maturity evolution through time.

        Parameters
        ----------
        time : ndarray
            Time array (Ma)
        ro_history : ndarray
            Ro evolution
        tr_history : ndarray, optional
            TR evolution
        layer_name : str
            Layer name
        figsize : tuple
            Figure size

        Returns
        -------
        fig : matplotlib.Figure
            Figure object
        """
        if tr_history is not None:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)
        else:
            fig, ax1 = plt.subplots(figsize=(8, 5))

        # Ro evolution
        ax1.plot(time, ro_history, linewidth=2.5, color="darkgreen", marker="o", markersize=4)
        ax1.set_xlabel("Time (Ma)", fontsize=12, weight="bold")
        ax1.set_ylabel("Ro (%)", fontsize=12, weight="bold")
        ax1.set_title(f"Vitrinite Reflectance Evolution - {layer_name}", fontsize=13, weight="bold")
        ax1.set_yscale("log")
        ax1.grid(True, alpha=0.3)

        # Add maturity zones
        ax1.axhspan(0.5, 1.3, alpha=0.2, color="yellow", label="Oil Window")
        ax1.axhspan(1.3, 2.0, alpha=0.2, color="orange", label="Gas Window")
        ax1.legend(loc="best")

        if tr_history is not None:
            # TR evolution
            ax2.plot(time, tr_history * 100, linewidth=2.5, color="purple", marker="s", markersize=4)
            ax2.fill_between(time, 0, tr_history * 100, alpha=0.3, color="purple")
            ax2.set_xlabel("Time (Ma)", fontsize=12, weight="bold")
            ax2.set_ylabel("Transformation Ratio (%)", fontsize=12, weight="bold")
            ax2.set_title(f"HC Generation - {layer_name}", fontsize=13, weight="bold")
            ax2.set_ylim(0, 100)
            ax2.grid(True, alpha=0.3)

        plt.tight_layout()
        return fig
