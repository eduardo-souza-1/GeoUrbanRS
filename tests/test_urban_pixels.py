import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path

import numpy as np
from PIL import Image
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from shapely.geometry import box

from src.boundaries import AREA_CRS
from src.build_statewide_pixels import binary_classes, render_municipality, validate_sources
from src.build_urban_pixels import classify


class PixelClassesTests(unittest.TestCase):
    def test_gain_loss_and_invalid_remain_distinct(self):
        initial = np.array([[24, 15, 24, 15, 0]])
        current = np.array([[24, 24, 3, 15, 24]])
        valid = np.array([[True, True, True, True, False]])
        self.assertEqual(classify(initial, current, valid).tolist(), [[2, 3, 4, 1, 0]])

    def test_binary_export_preserves_nonurban_zero_and_rejects_changing_mask(self):
        initial = np.array([[1, 0, 1, 0, 255]], dtype=np.uint8)
        current = np.array([[1, 1, 0, 0, 255]], dtype=np.uint8)
        territory = np.ones(initial.shape, dtype=bool)
        self.assertEqual(binary_classes(initial, current, territory).tolist(), [[2, 3, 4, 1, 5]])
        current[0, 4] = 0
        with self.assertRaisesRegex(ValueError, "máscara varia"):
            binary_classes(initial, current, territory)

    def test_split_export_merges_seam_and_checks_missing_parts(self):
        with ExitStack() as stack, tempfile.TemporaryDirectory() as directory:
            sources = []
            for x, value in [(0, 0), (60, 1)]:
                memory = stack.enter_context(MemoryFile())
                ds = stack.enter_context(
                    memory.open(
                        driver="GTiff",
                        width=2,
                        height=2,
                        count=41,
                        dtype="uint8",
                        nodata=255,
                        crs=AREA_CRS,
                        transform=from_origin(x, 60, 30, 30),
                    )
                )
                data = np.full((41, 2, 2), value, dtype=np.uint8)
                data[-1] = 1 - value
                ds.write(data)
                ds.descriptions = tuple(f"classification_{y}" for y in range(1985, 2026))
                sources.append(ds)
            validate_sources(sources)
            props = {"CD_MUN": "test", "NM_MUN": "Município de teste"}
            report = render_municipality(sources, box(0, 0, 120, 60), props, Path(directory))
            self.assertEqual(report["excluded_territory_pixels"], 0)
            self.assertAlmostEqual(report["years"][-1]["new_since_1985_ha"], 0.36)
            self.assertAlmostEqual(report["years"][-1]["no_longer_urban_ha"], 0.36)
            with Image.open(Path(directory) / "test/2025.png") as image:
                self.assertEqual(image.size, (4, 2))
                self.assertEqual(np.asarray(image).tolist(), [[3, 3, 4, 4]] * 2)
            # Polygon edges must not move the source grid or invent new centers.
            render_municipality(sources, box(16, 1, 119, 59), props, Path(directory))
            with Image.open(Path(directory) / "test/2025.png") as image:
                self.assertEqual(np.asarray(image).tolist(), [[0, 3, 4, 4]] * 2)
            with self.assertRaisesRegex(ValueError, "Faltam partes"):
                render_municipality(sources[:1], box(0, 0, 120, 60), props, Path(directory))
