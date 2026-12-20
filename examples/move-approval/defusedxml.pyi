# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
"""Surface used by the pilot in the shared, dependency-free type check."""

from xml.etree.ElementTree import ElementTree as Tree

class ElementTree:
    @staticmethod
    def parse(source: str, *, forbid_dtd: bool) -> Tree: ...
