#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Uninsta - A modern Windows application uninstaller

This is the main entry point for the Uninsta application.
It simply imports and calls the main function from the src package.
"""

import os
import sys

# Add the current directory to sys.path to allow imports from src
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the main function from src.main
from src.main import main

if __name__ == "__main__":
    main()