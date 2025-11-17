"""Setup script for Petro Basin Modeling System."""

from setuptools import setup, find_packages

setup(
    packages=find_packages(where="."),
    package_dir={"": "."},
    include_package_data=True,
)
