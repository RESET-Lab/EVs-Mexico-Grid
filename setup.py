"""
Setup script for backward compatibility.
This file is optional when using pyproject.toml (PEP 517/518).
It's included for tools that haven't fully migrated to pyproject.toml.
"""

from setuptools import setup

# This setup.py simply defers to pyproject.toml
# Modern pip will use pyproject.toml directly
setup()

