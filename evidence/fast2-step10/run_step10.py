"""Compare the step 10 distance grid with B and misa77 using the step 9 runner."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step9"))
from run_step9 import suite


binary, source, archives, log = (Path(arg).resolve() for arg in sys.argv[1:])
points = {"b": ("silesia-paired", "wide"), "misa": ("silesia-misa", "misa")}
seen = {(archives / name).resolve() for name, _ in points.values()}
for penalty in (1, 2, 4, 8):
    name = f"silesia-distance-{penalty}"
    target = (archives / name).resolve()
    if target not in seen:
        points[f"d{penalty}"] = (name, "wide")
        seen.add(target)
suite(binary, source, archives, log, points=points, aa_point="b")
