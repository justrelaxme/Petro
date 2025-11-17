"""Physical constants and unit conversions for basin modeling."""

from typing import Final
import numpy as np


class Units:
    """Physical constants and unit conversions."""

    # Physical constants
    GAS_CONSTANT: Final[float] = 8.314462618  # J/(mol·K) - Universal gas constant
    STEFAN_BOLTZMANN: Final[float] = 5.670374419e-8  # W/(m²·K⁴)
    AVOGADRO: Final[float] = 6.02214076e23  # mol⁻¹

    # Reference conditions
    SURFACE_TEMP_C: Final[float] = 15.0  # °C - Standard surface temperature
    SURFACE_TEMP_K: Final[float] = 288.15  # K
    KELVIN_OFFSET: Final[float] = 273.15  # °C to K conversion

    # Common conversions
    MPA_TO_PA: Final[float] = 1e6  # MPa to Pa
    KPA_TO_PA: Final[float] = 1e3  # kPa to Pa
    BAR_TO_PA: Final[float] = 1e5  # bar to Pa
    ATM_TO_PA: Final[float] = 101325.0  # atm to Pa

    KM_TO_M: Final[float] = 1000.0  # km to m
    M_TO_KM: Final[float] = 1e-3  # m to km

    MA_TO_YEARS: Final[float] = 1e6  # Million years to years
    YEARS_TO_MA: Final[float] = 1e-6  # Years to million years
    YEARS_TO_SECONDS: Final[float] = 31557600.0  # Years to seconds (365.25 days)
    MA_TO_SECONDS: Final[float] = 31557600.0 * 1e6  # Ma to seconds

    # Density (kg/m³)
    WATER_DENSITY: Final[float] = 1000.0  # Fresh water
    SEAWATER_DENSITY: Final[float] = 1025.0  # Sea water
    OIL_DENSITY: Final[float] = 850.0  # Typical oil
    GAS_DENSITY: Final[float] = 200.0  # Natural gas (STP)

    # Gravitational acceleration (m/s²)
    GRAVITY: Final[float] = 9.80665

    # Heat flow units
    MW_M2_TO_HFU: Final[float] = 23.9  # mW/m² to HFU (Heat Flow Unit)
    HFU_TO_MW_M2: Final[float] = 1.0 / 23.9

    @staticmethod
    def celsius_to_kelvin(temp_c: float | np.ndarray) -> float | np.ndarray:
        """Convert temperature from Celsius to Kelvin."""
        return temp_c + Units.KELVIN_OFFSET

    @staticmethod
    def kelvin_to_celsius(temp_k: float | np.ndarray) -> float | np.ndarray:
        """Convert temperature from Kelvin to Celsius."""
        return temp_k - Units.KELVIN_OFFSET

    @staticmethod
    def depth_to_pressure(depth_m: float | np.ndarray, density: float = None) -> float | np.ndarray:
        """
        Convert depth to lithostatic pressure.

        Parameters
        ----------
        depth_m : float or array
            Depth in meters
        density : float, optional
            Average density in kg/m³. Default is 2500 kg/m³ (typical sediment)

        Returns
        -------
        pressure : float or array
            Pressure in Pa
        """
        if density is None:
            density = 2500.0  # Typical sediment density
        return density * Units.GRAVITY * depth_m

    @staticmethod
    def ma_to_years(time_ma: float | np.ndarray) -> float | np.ndarray:
        """Convert time from Ma to years."""
        return time_ma * Units.MA_TO_YEARS

    @staticmethod
    def years_to_ma(time_years: float | np.ndarray) -> float | np.ndarray:
        """Convert time from years to Ma."""
        return time_years * Units.YEARS_TO_MA

    @staticmethod
    def ma_to_seconds(time_ma: float | np.ndarray) -> float | np.ndarray:
        """Convert time from Ma to seconds."""
        return time_ma * Units.MA_TO_SECONDS

    @staticmethod
    def mw_m2_to_hfu(heat_flow: float | np.ndarray) -> float | np.ndarray:
        """Convert heat flow from mW/m² to HFU."""
        return heat_flow * Units.MW_M2_TO_HFU

    @staticmethod
    def hfu_to_mw_m2(heat_flow: float | np.ndarray) -> float | np.ndarray:
        """Convert heat flow from HFU to mW/m²."""
        return heat_flow * Units.HFU_TO_MW_M2
