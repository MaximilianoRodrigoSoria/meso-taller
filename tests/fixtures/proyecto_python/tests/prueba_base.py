# -*- coding: utf-8 -*-
"""La prueba del fixture necesita una base Postgres real."""
from __future__ import annotations

import os
import unittest

from ejemplo.base import consultar_base


class TestBase(unittest.TestCase):
    def test_la_base_responde(self):
        conexion = os.environ["DATABASE_URL"]
        base, uno = consultar_base(conexion)
        self.assertEqual(base, "meso_taller")
        self.assertEqual(uno, 1)


if __name__ == "__main__":
    unittest.main()
