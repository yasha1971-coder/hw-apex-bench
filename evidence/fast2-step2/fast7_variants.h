#pragma once

#include <cstddef>
#include <cstdint>

bool fast7_control(const uint8_t*, size_t, uint8_t*, size_t);
bool fast7_masked(const uint8_t*, size_t, uint8_t*, size_t);
bool fast7_prefetch(const uint8_t*, size_t, uint8_t*, size_t);
bool fast7_both(const uint8_t*, size_t, uint8_t*, size_t);
