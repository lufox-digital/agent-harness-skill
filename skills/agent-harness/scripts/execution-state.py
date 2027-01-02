#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Run the portable task journal."""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name("execution.py")), run_name="__main__")
