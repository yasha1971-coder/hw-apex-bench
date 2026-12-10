#include "match_index.h"

#include <array>
#include <cstring>
#include <deque>
#include <fstream>
#include <iostream>
#include <limits>
#include <string>

namespace {
using Bytes = std::vector<uint8_t>;
using misa5::Choices;
constexpr int scale = 8;
constexpr int period = 255;
constexpr int header_size = 68;
static_assert(std::endian::native == std::endian::little);

void require(bool valid, const char* message) {
    if (!valid) throw std::runtime_error(message);
}

template<class T> T read(const uint8_t* source) {
    T value;
    std::memcpy(&value, source, sizeof(value));
    return value;
}

template<class T> void put(Bytes& data, size_t position, T value) {
    std::memcpy(data.data() + position, &value, sizeof(value));
}

void append_word(Bytes& bytes, uint32_t word) {
    const size_t old_size = bytes.size();
    bytes.resize(old_size + 4);
    put(bytes, old_size, word);
}

void append_extension(Bytes& bytes, int extension) {
    bytes.insert(bytes.end(), extension / period, 255);
    bytes.push_back(extension % period);
}

Bytes load(const char* name) {
    std::ifstream input(name, std::ios::binary | std::ios::ate);
    require(bool(input), "open input");
    const auto size = input.tellg();
    require(size >= 0, "input size");
    Bytes data(static_cast<size_t>(size));
    input.seekg(0);
    require(bool(input.read(reinterpret_cast<char*>(data.data()), size)), "read input");
    return data;
}

struct Score {
    int cost = std::numeric_limits<int>::max() / 2;
    int cycles = std::numeric_limits<int>::max() / 2;
    int end = -1;
};

bool better(Score a, Score b) {
    if (a.cost != b.cost) return a.cost < b.cost;
    if (a.cycles != b.cycles) return a.cycles < b.cycles;
    return a.end > b.end;
}

Score best(Score a, Score b) { return better(a, b) ? a : b; }

Score shift(Score s, int cost, int cycles = 0) {
    return s.end < 0 ? s : Score{s.cost + cost, s.cycles + cycles, s.end};
}

class Window {
public:
    void extend(Score score, int first) {
        if (score.end >= 0) {
            while (!scores.empty() && better(score, scores.back())) scores.pop_back();
            scores.push_back(score);
        }
        while (!scores.empty() && scores.front().end < first) scores.pop_front();
    }

    Score minimum() const { return scores.empty() ? Score{} : scores.front(); }

private:
    std::deque<Score> scores;
};

class Remainders {
public:
    void add(Score score) {
        if (score.end < 0) return;
        int node = 256 + score.end % period;
        if (!better(score, tree[node])) return;
        tree[node] = score;
        while ((node /= 2) > 0) tree[node] = best(tree[2 * node], tree[2 * node + 1]);
    }

    Score minimum(int first, int last) const {
        Score score;
        for (first += 256, last += 256; first < last; first /= 2, last /= 2) {
            if (first % 2) score = best(score, tree[first++]);
            if (last % 2) score = best(score, tree[--last]);
        }
        return score;
    }

private:
    Score tree[512]{};
};

int literal_cycles(int length) {
    if (length <= 16) return 0;
    if (length <= 32) return 2;
    return length <= 62 ? 4 : 7;
}

int literal_extension(int length) { return length < 63 ? 0 : 1 + (length - 63) / period; }
int match_extension(int length) { return length <= 64 ? 0 : 1 + (length - 65) / period; }

int match_cycles(int length, int tier) {
    return 8 + tier + (length > 32 ? 2 : 0) + (length > 64 ? 8 + (length + 63) / 64 : 0);
}

struct Params {
    int tiers;
    int min_match;
    int lambda;
};

template<class Visit> void edges(const Choices& choices, Params params, Visit visit) {
    int covered = params.min_match - 1;
    for (int tier = 0; tier < params.tiers; ++tier) {
        const auto match = choices[tier];
        for (int length = covered + 1; length <= std::min(64, match.length); ++length) {
            visit(length, match.distance, tier);
        }
        if (match.length > std::max(64, covered)) {
            auto escaped = [&](int length) {
                if (length > std::max(64, covered) && length < match.length) {
                    visit(length, match.distance, tier);
                }
            };
            for (const int length : {65, 96, 128, 192, 255}) escaped(length);
            for (int step = period; 64 + step < match.length; step *= 2) escaped(64 + step);
            visit(match.length, match.distance, tier);
        }
        covered = std::max(covered, std::min(64, match.length));
        // A farther source can offer a new longest endpoint even when it
        // shares all direct lengths. Fixed escape endpoints are harmless
        // duplicates, with the nearer source winning on work.
    }
}

struct Move {
    int previous = 0;
    int start = 0;
    int end = 0;
    int distance = 0;
};

struct Parse {
    Score total;
    std::vector<Move> moves;
};

Parse solve(const std::vector<Choices>& matches, Params params, bool exhaustive = false) {
    const int size = static_cast<int>(matches.size());
    std::vector<Score> costs(size + 1);
    std::vector<Move> trace(size + 1);
    costs[0] = {0, 0, 0};
    std::array<Window, 3> windows;
    Remainders long_runs;
    constexpr std::array<int, 3> lower{0, 17, 33}, upper{16, 32, 62};
    Score total;
    for (int p = 0; p <= size; ++p) {
        total = best(total, shift(costs[p], scale * (size - p)));
        if (p == size) break;
        Score from;
        if (exhaustive) {
            for (int end = 0; end <= p; ++end) {
                const int length = p - end, cycles = literal_cycles(length);
                const int cost = scale * (literal_extension(length) - end) + params.lambda * cycles;
                from = best(from, shift(costs[end], cost, cycles));
            }
        } else {
            for (int k = 0; k < 3 && p >= lower[k]; ++k) {
                const int end = p - lower[k], cycles = literal_cycles(lower[k]);
                windows[k].extend(shift(costs[end], -scale * end), p - upper[k]);
                from = best(from, shift(windows[k].minimum(), params.lambda * cycles, cycles));
            }
            if (p >= 63) {
                const int end = p - 63, split = end % period + 1;
                long_runs.add(shift(costs[end], -scale * (end + end / period)));
                const auto long_run = best(long_runs.minimum(0, split),
                                           shift(long_runs.minimum(split, period), -scale));
                const int cycles = literal_cycles(63);
                from = best(from, shift(long_run, scale * (1 + end / period) + params.lambda * cycles, cycles));
            }
        }
        edges(matches[p], params, [&](int length, int distance, int tier) {
            const int cycles = match_cycles(length, tier);
            const auto token = shift(from, scale * (p + 4 + match_extension(length)) + params.lambda * cycles, cycles);
            const int end = p + length;
            const Score candidate{token.cost, token.cycles, end};
            if (better(candidate, costs[end])) {
                costs[end] = candidate;
                trace[end] = {from.end, p, end, distance};
            }
        });
    }
    Parse result{total, {}};
    for (int end = total.end; end > 0; end = trace[end].previous) result.moves.push_back(trace[end]);
    std::reverse(result.moves.begin(), result.moves.end());
    return result;
}

size_t encode_block(Bytes& archive, const uint8_t* raw, const std::vector<Choices>& matches, Params params) {
    const auto parse = solve(matches, params);
    Bytes controls, extensions, literals;
    for (const auto& move : parse.moves) {
        const int ll = move.start - move.previous, ml = move.end - move.start;
        const uint32_t code = ml <= 64 ? ml - 5 : 63;
        append_word(controls, std::min(ll, 63) | (code << 6) | (uint32_t(move.distance - 64) << 12));
        if (ll >= 63) append_extension(extensions, ll - 63);
        if (ml > 64) append_extension(extensions, ml - 65);
        literals.insert(literals.end(), raw + move.previous, raw + move.start);
    }
    literals.insert(literals.end(), raw + parse.total.end, raw + matches.size());
    const int stored = static_cast<int>(controls.size() + extensions.size() + literals.size());
    require(scale * stored + params.lambda * parse.total.cycles == parse.total.cost, "archive cost mismatch");
    append_word(archive, parse.moves.size());
    append_word(archive, extensions.size());
    append_word(archive, matches.size() - parse.total.end);
    for (const auto* stream : {&controls, &extensions, &literals}) {
        archive.insert(archive.end(), stream->begin(), stream->end());
    }
    archive.insert(archive.end(), 64, 0);
    return parse.moves.size();
}

void self_test() {
    for (int test = 0; test < 12; ++test) {
        Bytes raw(170 + 29 * test);
        for (size_t i = 0; i < raw.size(); ++i) raw[i] = (i * i + (i >> (test % 3))) % (3 + test);
        const auto matches = misa5::SuffixMatches(raw.data(), raw.size()).find();
        for (size_t p = 64; p + 5 <= raw.size(); ++p) {
            size_t longest = 0;
            for (size_t q = 0; q + 64 <= p; ++q) {
                size_t k = 0;
                while (p + k < raw.size() && raw[p + k] == raw[q + k]) ++k;
                longest = std::max(longest, k);
            }
            require(static_cast<size_t>(matches[p][0].length) == longest, "suffix match differs from exhaustive search");
        }
        for (const int lambda : {0, 1, 2}) {
            const Params params{3, 5 + test % 2, lambda};
            const auto fast = solve(matches, params), slow = solve(matches, params, true);
            require(fast.total.cost == slow.total.cost && fast.total.cycles == slow.total.cycles, "parse differs from exhaustive search");
            Bytes block;
            encode_block(block, raw.data(), matches, params);
        }
    }
    std::cout << "suffix index and parse match exhaustive checks\n";
}
}

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string(argv[1]) == "--self-test") {
            self_test();
            return 0;
        }
        require(argc == 7, "usage: parse RAW STOCK_FAST8 OUTPUT WINDOW_KIB MIN_MATCH LAMBDA_EIGHTHS");
        const int window = std::stoi(argv[4]), min_match = std::stoi(argv[5]), lambda = std::stoi(argv[6]);
        require((window == 256 || window == 1024) && (min_match == 5 || min_match == 6) &&
                lambda >= 0 && lambda <= 2, "invalid parse parameters");
        const Params params{window == 256 ? 2 : 3, min_match, lambda};
        const Bytes raw = load(argv[1]), stock = load(argv[2]);
        require(stock.size() >= header_size && std::memcmp(stock.data(), "ACEPX2\0\0", 8) == 0 &&
                read<uint32_t>(stock.data() + 8) == 3 && read<uint32_t>(stock.data() + 40) == 5 &&
                read<uint64_t>(stock.data() + 12) == raw.size(), "stock fast 8 header");
        const auto block_size = read<uint32_t>(stock.data() + 20), blocks = read<uint32_t>(stock.data() + 24);
        require(block_size && block_size <= 1u << 20 && blocks == (raw.size() + block_size - 1) / block_size,
                "stock block dimensions");
        const size_t body = header_size + 8ull * (blocks + 1);
        require(body <= stock.size(), "stock index size");
        Bytes archive(stock.begin(), stock.begin() + body);
        uint64_t tokens = 0;
        for (uint32_t i = 0; i < blocks; ++i) {
            const size_t begin = size_t(i) * block_size;
            const int size = std::min<size_t>(block_size, raw.size() - begin);
            put<uint64_t>(archive, header_size + 8ull * i, archive.size() - body);
            const auto matches = misa5::SuffixMatches(raw.data() + begin, size).find();
            tokens += encode_block(archive, raw.data() + begin, matches, params);
            if (i % 16 == 15 || i + 1 == blocks) std::cerr << "blocks " << i + 1 << "/" << blocks << "\n";
        }
        put<uint64_t>(archive, 44, archive.size() - body);
        put<uint64_t>(archive, header_size + 8ull * blocks, archive.size() - body);
        std::ofstream output(argv[3], std::ios::binary);
        require(bool(output.write(reinterpret_cast<const char*>(archive.data()), archive.size())), "write archive");
        std::cout << "{\"bytes\":" << archive.size() << ",\"tokens\":" << tokens
                  << ",\"window_kib\":" << window << ",\"min_match\":" << min_match
                  << ",\"lambda_eighths\":" << lambda << "}\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return 1;
    }
}
