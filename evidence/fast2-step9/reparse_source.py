"""Generate the step 9 variant of the checked step 6 optimal parser."""

from pathlib import Path
import sys


original, generated = map(Path, sys.argv[1:])
source = original.read_text()
for before, after in (
    ("Window short_runs, medium_runs;", "Window short_runs, medium_runs, wide_runs;"),
    (
        """        short_runs.extend(shift(costs[p], -scale * p), p - 32);
        if (p >= 33) {
            const int end = p - 33;
            medium_runs.extend(shift(costs[end], -scale * end), p - 62);
        }""",
        """        short_runs.extend(shift(costs[p], -scale * p), p - 16);
        if (p >= 17) {
            const int end = p - 17;
            medium_runs.extend(shift(costs[end], -scale * end), p - 32);
        }
        if (p >= 33) {
            const int end = p - 33;
            wide_runs.extend(shift(costs[end], -scale * end), p - 62);
        }""",
    ),
    (
        "Score from = best(short_runs.minimum(), shift(medium_runs.minimum(), weight, 1));",
        """Score from = best(short_runs.minimum(), shift(medium_runs.minimum(), weight, 1));
        from = best(from, shift(wide_runs.minimum(), 2 * weight, 2));""",
    ),
    ("+ 2 * weight, 2));", "+ 3 * weight, 3));"),
    (
        "uint64_t branch_units = 0;",
        """uint64_t branch_units = 0;
    uint64_t short_pairs = 0;
    uint64_t quartets = 0;""",
    ),
    (
        "Bytes controls, extras, literals;",
        """Bytes controls, extras, literals;
    unsigned streak = 0;""",
    ),
    (
        "const int ml = move.end - move.start;",
        """const int ml = move.end - move.start;
        if (ll <= 16) {
            ++archive.short_pairs;
            if (++streak == 4) {
                ++archive.quartets;
                streak = 0;
            }
        } else {
            streak = 0;
        }""",
    ),
    (
        'Archive variants[] = {{"optimal-bytes", 0, front}, {"optimal-branches", 1, front}};',
        'Archive variants[] = {{"paired-w0", 0, front}, {"paired-w2", 2, front}, '
        '{"paired-w4", 4, front}, {"paired-w8", 8, front}};',
    ),
    (
        '<< ",\\"tokens\\":" << variant.tokens << ",\\"branch_units\\":" << variant.branch_units << "}\\n";',
        '<< ",\\"tokens\\":" << variant.tokens << ",\\"work_units\\":" << variant.branch_units'
        '\n                      << ",\\"short_pairs\\":" << variant.short_pairs'
        '\n                      << ",\\"quartets\\":" << variant.quartets << "}\\n";',
    ),
):
    if source.count(before) != 1:
        raise ValueError(f"step 6 source anchor differs: {before}")
    source = source.replace(before, after)
generated.write_text(source)
