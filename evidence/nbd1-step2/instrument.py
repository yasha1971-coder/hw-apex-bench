#!/usr/bin/env python3
"""Generate a private copy of the exact API source with legacy phase timers."""

import sys
from pathlib import Path


def insert(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"instrumentation anchor is missing or ambiguous: {before}")
    return source.replace(before, after)


src, out = map(Path, sys.argv[1:])
main = (src / "aceapex_main.cpp").read_text()
main = insert(main, "size_t r=ZSTD_decompress(dst,raw,src,csz);",
              "size_t r=legacy_zstd(dst,raw,src,csz);")
(out / "aceapex_main_profile.cpp").write_text(main)

api = (src / "aceapex_api.cpp").read_text()
api = insert(api, '#include "aceapex_main.cpp"', '#include "aceapex_main_profile.cpp"')
left, region = api.split("static int64_t ax_decompress_region_impl(", 1)
region, right = region.split("// BATCH.", 1)
region = insert(region, '    const uint8_t* p = (const uint8_t*)src;',
                '    phase_begin();\n    const uint8_t* p = (const uint8_t*)src;')
region = insert(region, "    size_t lit_sz = 0, wl=0, wo=0, wn=0, wc=0;",
                "    phase_end(&Phases::lookup);\n    phase_decode_begin();\n"
                "    size_t lit_sz = 0, wl=0, wo=0, wn=0, wc=0;")
region = insert(region, "    memcpy(dst, span + (size_t)(offset - span_start), (size_t)length);",
                "    phase_decode_end();\n    phase_begin();\n"
                "    memcpy(dst, span + (size_t)(offset - span_start), (size_t)length);\n"
                "    phase_end(&Phases::copy);")
(out / "aceapex_api_profile.cpp").write_text(left + "static int64_t ax_decompress_region_impl(" +
                                             region + "// BATCH." + right)
