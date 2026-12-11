#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Entrada del módulo taller: `python taller.py <operacion>`.

El objeto JSON llega por stdin y la respuesta sale por stdout. El contrato está en
`docs/contrato-taller.md`; la implementación vive en el paquete `meso_taller`.
"""
from __future__ import annotations

import sys

from meso_taller.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
