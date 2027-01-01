#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Print a snapshot or compare two saved snapshots with diff A B."""

import json
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    if sys.argv[1:2] != ["diff"]:
        sys.argv.insert(1, "snapshot")
    print(
        json.dumps(
            runpy.run_path(str(Path(__file__).with_name("execution.py")))["main"](),
            sort_keys=True,
        )
    )
