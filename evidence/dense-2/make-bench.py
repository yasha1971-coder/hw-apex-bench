#!/usr/bin/env python3
"""Adapt the unchanged dense-1 harness for decode-only perf and candidate selection."""

import sys
from pathlib import Path


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"unexpected benchmark source: {old}")
    return source.replace(old, new)


def main():
    base, output, *candidate = map(Path, sys.argv[1:])
    source = base.read_text()
    source = replace(source, '#include "dense.h"', '#include "dense.h"\n' + (
        '#include "decoder.h"' if candidate else ''))
    marker = 'void measure(const fs::path& source'
    source = replace(source, marker, '''void perf_switch(const char* command) {
    const char* control = std::getenv("FAST2_PERF_CONTROL");
    const char* ack = std::getenv("FAST2_PERF_ACK");
    if (!control || !ack) return;
    std::ofstream out(control);
    std::ifstream in(ack);
    if (!(out << command << std::endl)) throw std::runtime_error("perf control");
    std::string reply;
    if (!std::getline(in, reply) || reply != "ack") throw std::runtime_error("perf ack");
}

''' + marker)
    source = replace(source, '    const auto start = Clock::now();',
                     '    perf_switch("enable");\n    const auto start = Clock::now();')
    source = replace(source, '    } while (elapsed < seconds);',
                     '    } while (elapsed < seconds);\n    perf_switch("disable");')
    if candidate:
        source = replace(source, 'const bool equal = dense',
                         'const bool equal = codec == "table"\n'
                         '            ? dense2::decode(archive.data(), archive.size(), output.data(), raw.size())\n'
                         '            : dense')
        source = replace(source, '(codec == "dense" || codec == "misa")',
                         '(codec == "table" || codec == "dense" || codec == "misa")')
    output.write_text(source)


if __name__ == '__main__':
    main()
