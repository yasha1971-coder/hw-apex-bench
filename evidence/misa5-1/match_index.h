#pragma once

#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <stdexcept>
#include <vector>

#include "libsais.h"

namespace misa5 {

struct Match {
    int length = 0;
    int distance = 0;
};
using Choices = std::array<Match, 3>;

class ActiveRanks {
public:
    explicit ActiveRanks(int size) {
        for (int words = (size + 63) / 64; ; words = (words + 63) / 64) {
            levels.emplace_back(words);
            if (words == 1) break;
        }
    }

    void update(int rank, bool insert) {
        for (auto& row : levels) {
            const int word = rank / 64;
            const uint64_t bit = uint64_t{1} << (rank % 64);
            const bool before = row[word] != 0;
            if (insert) row[word] |= bit;
            else row[word] &= ~bit;
            if (before == (row[word] != 0)) return;
            rank = word;
        }
    }

    int previous(int rank) const { return previous_in(0, rank); }
    int next(int rank) const { return next_in(0, rank); }

private:
    std::vector<std::vector<uint64_t>> levels;

    int previous_in(size_t level, int rank) const {
        if (rank < 0 || level == levels.size()) return -1;
        const auto& row = levels[level];
        const int word = rank / 64;
        const uint64_t visible = row[word] & (~uint64_t{0} >> (63 - rank % 64));
        if (visible) return word * 64 + 63 - std::countl_zero(visible);
        const int previous_word = previous_in(level + 1, word - 1);
        return previous_word < 0 ? -1 : previous_word * 64 + 63 - std::countl_zero(row[previous_word]);
    }

    int next_in(size_t level, int rank) const {
        if (level == levels.size()) return -1;
        const auto& row = levels[level];
        const int word = rank / 64;
        if (word >= static_cast<int>(row.size())) return -1;
        const uint64_t visible = row[word] & (~uint64_t{0} << (rank % 64));
        if (visible) return word * 64 + std::countr_zero(visible);
        const int next_word = next_in(level + 1, word + 1);
        return next_word < 0 ? -1 : next_word * 64 + std::countr_zero(row[next_word]);
    }
};

class SuffixMatches {
public:
    SuffixMatches(const uint8_t* input, int size)
        : sa(size), ranks(size), lcp(size), prefix(size), suffix(size) {
        std::vector<int32_t> plcp(size);
        if (libsais(input, sa.data(), size, 0, nullptr) ||
                libsais_plcp(input, sa.data(), plcp.data(), size) ||
                libsais_lcp(plcp.data(), sa.data(), lcp.data(), size)) {
            throw std::runtime_error("suffix index");
        }
        for (int i = 0; i < size; ++i) ranks[sa[i]] = i;
        table.emplace_back();
        for (int b = 0; b < size; b += block) {
            const int e = std::min(size, b + block);
            prefix[b] = lcp[b];
            for (int i = b + 1; i < e; ++i) prefix[i] = std::min(prefix[i - 1], lcp[i]);
            suffix[e - 1] = lcp[e - 1];
            for (int i = e - 2; i >= b; --i) suffix[i] = std::min(suffix[i + 1], lcp[i]);
            table[0].push_back(prefix[e - 1]);
        }
        const int blocks = static_cast<int>(table[0].size());
        for (int span = 2; span <= blocks; span *= 2) {
            const auto& last = table.back();
            std::vector<int> next(blocks - span + 1);
            for (size_t i = 0; i < next.size(); ++i) next[i] = std::min(last[i], last[i + span / 2]);
            table.push_back(std::move(next));
        }
    }

    std::vector<Choices> find() const {
        const int size = static_cast<int>(sa.size());
        std::array<ActiveRanks, 3> active{ActiveRanks(size), ActiveRanks(size), ActiveRanks(size)};
        constexpr std::array<int, 3> low{64, 32769, 262145};
        const std::array<int, 3> high{32768, 262144, size};
        std::vector<Choices> result(size);
        for (int p = 64; p + 5 <= size; ++p) {
            for (int tier = 0; tier < 3; ++tier) {
                if (p >= low[tier]) active[tier].update(ranks[p - low[tier]], true);
                if (p > high[tier]) active[tier].update(ranks[p - high[tier] - 1], false);
                const int rank = ranks[p];
                for (const int source : {active[tier].previous(rank - 1), active[tier].next(rank + 1)}) {
                    if (source < 0) continue;
                    const int length = common_prefix(rank, source);
                    const int distance = p - sa[source];
                    auto& best = result[p][tier];
                    if (length > best.length || (length == best.length && distance < best.distance)) {
                        best = {length, distance};
                    }
                }
            }
        }
        return result;
    }

private:
    static constexpr int block = 32;
    std::vector<int32_t> sa, ranks, lcp, prefix, suffix;
    std::vector<std::vector<int>> table;

    int common_prefix(int a, int b) const {
        const int lo = std::min(a, b) + 1, hi = std::max(a, b);
        const int first = lo / block, last = hi / block;
        if (first == last) return *std::min_element(lcp.begin() + lo, lcp.begin() + hi + 1);
        int answer = std::min(suffix[lo], prefix[hi]);
        const auto interior = static_cast<unsigned>(last - first - 1);
        if (interior) {
            const unsigned level = std::bit_width(interior) - 1;
            answer = std::min({answer, table[level][first + 1], table[level][last - (1u << level)]});
        }
        return answer;
    }
};

} // namespace misa5
