"""
Transient thermal modeling for basin evolution.

Solves 1D heat diffusion equation:
∂T/∂t = α × ∂²T/∂z²

where α = k/(ρ×cp) is thermal diffusivity.

Used for:
- Rift basin cooling
- Erosion/uplift events
- Rapid sedimentation
"""

from typing import Dict, Optional, Tuple
import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve
from pydantic import BaseModel, Field
from loguru import logger


class TransientThermalModel(BaseModel):
    """
    1D transient heat conduction model.

    Uses implicit finite difference method (Crank-Nicolson scheme)
    for numerical stability.
    """

    model_config = {"arbitrary_types_allowed": True}

    thermal_diffusivity: float = Field(
        1e-6, ge=1e-7, le=1e-5, description="Thermal diffusivity (m²/s)"
    )
    surface_temperature: float = Field(15.0, description="Surface temperature (°C)")
    basal_heat_flow: float = Field(60.0, description="Basal heat flow (mW/m²)")
    depth_max: float = Field(5000.0, description="Maximum depth (m)")
    nz: int = Field(100, ge=20, description="Number of depth nodes")
    dt: float = Field(1e4, description="Time step (years)")

    def solve_transient(
        self,
        initial_temperature: np.ndarray,
        duration: float,
        basal_heat_flow_history: Optional[Dict[float, float]] = None,
    ) -> Dict[str, np.ndarray]:
        """
        Solve transient heat equation.

        Parameters
        ----------
        initial_temperature : ndarray
            Initial temperature profile (°C) [nz]
        duration : float
            Duration to simulate (years)
        basal_heat_flow_history : dict, optional
            Heat flow vs time {time_years: heat_flow_mw_m2}

        Returns
        -------
        results : dict
            - temperature_final: Final temperature profile (°C)
            - time_array: Time points (years)
            - temperature_history: Temperature evolution [nz, nt]
        """
        # Setup grid
        dz = self.depth_max / (self.nz - 1)
        z = np.linspace(0, self.depth_max, self.nz)

        # Time discretization
        n_steps = int(duration / self.dt)
        time_array = np.linspace(0, duration, n_steps)

        # Convert dt to seconds
        dt_seconds = self.dt * 365.25 * 24 * 3600

        # Stability criterion (for explicit scheme): α×dt/dz² < 0.5
        # We use implicit scheme, so less restrictive
        stability = self.thermal_diffusivity * dt_seconds / (dz**2)
        if stability > 10.0:
            logger.warning(
                f"Large stability number {stability:.1f}. Consider smaller time step."
            )

        # Initialize
        T = initial_temperature.copy()
        T_history = np.zeros((self.nz, n_steps))

        # Crank-Nicolson parameter (0.5 for Crank-Nicolson, 1.0 for fully implicit)
        theta = 0.5

        # Coefficient
        r = self.thermal_diffusivity * dt_seconds / (dz**2)

        # Build matrices for implicit scheme
        # (I - θ×r×L)×T^(n+1) = (I + (1-θ)×r×L)×T^n + BC

        # Tridiagonal matrix for Laplacian
        main_diag = np.ones(self.nz) * (1 + 2 * theta * r)
        off_diag = np.ones(self.nz - 1) * (-theta * r)

        # Boundary conditions
        main_diag[0] = 1.0  # Surface: fixed temperature
        off_diag[0] = 0.0
        main_diag[-1] = 1.0 + theta * r  # Bottom: heat flow BC
        off_diag[-1] = -theta * r

        A = diags([off_diag, main_diag, off_diag], [-1, 0, 1], format="csc")

        # RHS matrix
        main_diag_rhs = np.ones(self.nz) * (1 - 2 * (1 - theta) * r)
        off_diag_rhs = np.ones(self.nz - 1) * ((1 - theta) * r)

        # Time integration
        for i in range(n_steps):
            # Update basal heat flow if provided
            if basal_heat_flow_history:
                t_current = time_array[i]
                # Interpolate heat flow
                times = np.array(sorted(basal_heat_flow_history.keys()))
                hfs = np.array([basal_heat_flow_history[t] for t in times])
                hf = np.interp(t_current, times, hfs)
            else:
                hf = self.basal_heat_flow

            # Right-hand side
            b = T.copy()
            b[1:-1] = (
                (1 - theta) * r * T[:-2]
                + (1 - 2 * (1 - theta) * r) * T[1:-1]
                + (1 - theta) * r * T[2:]
            )

            # Boundary conditions
            b[0] = self.surface_temperature  # Surface BC
            # Bottom: Neumann BC (heat flow)
            # q = -k × dT/dz => dT/dz = -q/k
            # Assuming thermal conductivity k = 2.5 W/m/K
            k_thermal = 2.5  # W/m/K
            dTdz_bottom = -(hf * 1e-3) / k_thermal  # Convert mW/m² to W/m²
            b[-1] = T[-1] + (1 - theta) * r * (T[-2] - T[-1]) + theta * r * dz * dTdz_bottom

            # Solve
            T = spsolve(A, b)

            # Store
            T_history[:, i] = T

        logger.info(
            f"Transient thermal simulation completed: {duration:.0f} years, {n_steps} steps"
        )

        return {
            "temperature_final": T,
            "time_array": time_array,
            "temperature_history": T_history,
            "depth": z,
        }

    def rift_basin_cooling(
        self,
        rift_duration: float,
        post_rift_duration: float,
        rift_heat_flow: float = 80.0,
        post_rift_heat_flow: float = 55.0,
    ) -> Dict[str, np.ndarray]:
        """
        Model rift basin thermal evolution.

        McKenzie (1978) rift model:
        1. Syn-rift: elevated heat flow
        2. Post-rift: thermal subsidence and cooling

        Parameters
        ----------
        rift_duration : float
            Duration of rifting (years)
        post_rift_duration : float
            Post-rift duration (years)
        rift_heat_flow : float
            Heat flow during rifting (mW/m²)
        post_rift_heat_flow : float
            Final heat flow after cooling (mW/m²)

        Returns
        -------
        results : dict
            Temperature evolution through rift and post-rift
        """
        logger.info(
            f"Modeling rift basin: {rift_duration:.0f} yr rift + {post_rift_duration:.0f} yr post-rift"
        )

        # Initial steady-state with rift heat flow
        dz = self.depth_max / (self.nz - 1)
        z = np.linspace(0, self.depth_max, self.nz)

        # Initial temperature (steady-state at rift heat flow)
        k_thermal = 2.5  # W/m/K
        geothermal_gradient = (rift_heat_flow * 1e-3) / k_thermal * 1000  # °C/km
        T_initial = self.surface_temperature + geothermal_gradient * z / 1000.0

        # Rift phase
        logger.info(f"  Phase 1: Rifting ({rift_duration:.0f} years)")
        rift_results = self.solve_transient(
            T_initial,
            rift_duration,
            basal_heat_flow_history={0: rift_heat_flow, rift_duration: rift_heat_flow},
        )

        # Post-rift cooling
        logger.info(f"  Phase 2: Post-rift cooling ({post_rift_duration:.0f} years)")

        # Exponential decay of heat flow
        tau = 60e6  # Thermal time constant ~60 Ma
        n_post_rift = int(post_rift_duration / self.dt)
        time_post_rift = np.linspace(0, post_rift_duration, n_post_rift)

        heat_flow_decay = {}
        for t in time_post_rift:
            hf = post_rift_heat_flow + (rift_heat_flow - post_rift_heat_flow) * np.exp(
                -t / tau
            )
            heat_flow_decay[t] = hf

        post_rift_results = self.solve_transient(
            rift_results["temperature_final"], post_rift_duration, heat_flow_decay
        )

        # Combine results
        total_time = np.concatenate(
            [rift_results["time_array"], rift_duration + post_rift_results["time_array"]]
        )
        total_temp_history = np.concatenate(
            [rift_results["temperature_history"], post_rift_results["temperature_history"]],
            axis=1,
        )

        return {
            "depth": z,
            "time": total_time,
            "temperature_history": total_temp_history,
            "temperature_final": post_rift_results["temperature_final"],
            "rift_duration": rift_duration,
            "post_rift_duration": post_rift_duration,
        }


def mckenzie_stretching_factor(
    crustal_thickness_initial: float = 35000.0,
    crustal_thickness_final: float = 25000.0,
) -> float:
    """
    Calculate McKenzie stretching factor β.

    β = T_initial / T_final

    Parameters
    ----------
    crustal_thickness_initial : float
        Initial crustal thickness (m)
    crustal_thickness_final : float
        Final crustal thickness after rifting (m)

    Returns
    -------
    beta : float
        Stretching factor β (>1 for extension)
    """
    beta = crustal_thickness_initial / crustal_thickness_final
    return beta


def calculate_heat_flow_from_beta(
    beta: float, time_since_rift: float, background_hf: float = 55.0
) -> float:
    """
    Calculate heat flow based on McKenzie model.

    q(t) = q₀ × [1 + (β - 1) × exp(-t/τ)]

    Parameters
    ----------
    beta : float
        Stretching factor
    time_since_rift : float
        Time since rifting (years)
    background_hf : float
        Background heat flow (mW/m²)

    Returns
    -------
    heat_flow : float
        Heat flow at given time (mW/m²)
    """
    tau = 60e6  # Thermal time constant ~60 Ma
    hf = background_hf * (1.0 + (beta - 1.0) * np.exp(-time_since_rift / tau))
    return hf


def estimate_rift_heat_flow(beta: float, background_hf: float = 55.0) -> float:
    """
    Estimate peak syn-rift heat flow from stretching factor.

    Parameters
    ----------
    beta : float
        Stretching factor
    background_hf : float
        Background heat flow (mW/m²)

    Returns
    -------
    rift_hf : float
        Syn-rift heat flow (mW/m²)
    """
    return background_hf * beta
