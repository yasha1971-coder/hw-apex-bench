#include <algorithm>
#include <cstdint>
#include <cstring>
#include <deque>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Bytes = std::vector<uint8_t>;
constexpr int min_match = 5;
constexpr int max_match = 32;
constexpr int scale = 4;
constexpr int inf = 1 << 29;
constexpr int header = 68;
constexpr int literal_period = 255;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

template<class T> T read(const uint8_t* p) {
    T result;
    std::memcpy(&result, p, sizeof result);
    return result;
}

template<class T> void put(Bytes& bytes, size_t at, T value) {
    std::memcpy(bytes.data() + at, &value, sizeof value);
}

template<class T> void append(Bytes& bytes, T value) {
    size_t at = bytes.size();
    bytes.resize(at + sizeof value);
    put(bytes, at, value);
}

Bytes load(const char* name) {
    std::ifstream input(name, std::ios::binary | std::ios::ate);
    require(bool(input), "open input");
    const auto size = input.tellg();
    require(size >= 0, "input size");
    Bytes result(static_cast<size_t>(size));
    input.seekg(0);
    require(bool(input.read(reinterpret_cast<char*>(result.data()), size)), "read input");
    return result;
}

struct Match {
    int len = 0;
    int distance = 0;
};

int extension(const uint8_t*& ext, const uint8_t* end) {
    int value = 0;
    while (ext < end) {
        int byte = *ext++;
        value += byte;
        if (byte != 255) return value;
    }
    throw std::runtime_error("truncated stock extension");
}

void stock_matches(std::vector<Match>& matches, const uint8_t* block, size_t length) {
    require(length >= 76, "stock block size");
    const auto count = read<uint32_t>(block);
    const auto extras = read<uint32_t>(block + 4);
    const auto tail = read<uint32_t>(block + 8);
    require(12ull + 4ull * count + extras + tail + 64 <= length, "stock block layout");
    const auto* ext = block + 12 + 4 * count;
    const auto* ext_end = ext + extras;
    int p = 0;
    for (uint32_t i = 0; i < count; ++i) {
        const auto word = read<uint32_t>(block + 12 + 4 * i);
        int ll = word & 63;
        const int code = (word >> 6) & 63;
        const int distance = (word >> 12) + 64;
        if (ll == 63) ll += extension(ext, ext_end);
        int ml = code == 63 ? 65 + extension(ext, ext_end) : code + min_match;
        p += ll;
        require(distance <= p && p + ml <= static_cast<int>(matches.size()), "stock match bounds");
        for (int j = 0; j + min_match <= ml; ++j)
            matches[p + j] = {std::min(max_match, ml - j), distance};
        p += ml;
    }
    require(ext == ext_end && p + tail == matches.size(), "stock block cursors");
}

int common_prefix(const uint8_t* a, const uint8_t* b, int limit) {
    int n = 0;
    for (; n + 8 <= limit; n += 8) {
        uint64_t different = read<uint64_t>(a + n) ^ read<uint64_t>(b + n);
        if (different) return n + __builtin_ctzll(different) / 8;
    }
    while (n < limit && a[n] == b[n]) ++n;
    return n;
}

void find_matches(const uint8_t* raw, std::vector<Match>& matches) {
    constexpr int hash_bits = 19;
    std::vector<int> heads(1 << hash_bits, -1), link(matches.size(), -1);
    auto hash = [&](int p) {
        const uint64_t key = read<uint32_t>(raw + p) | (uint64_t(raw[p + 4]) << 32);
        return (key * UINT64_C(0x9e3779b97f4a7c15)) >> (64 - hash_bits);
    };
    const int n = static_cast<int>(matches.size());
    for (int p = 64; p + min_match <= n; ++p) {
        const auto slot = hash(p - 64);
        link[p - 64] = heads[slot];
        heads[slot] = p - 64;
        const int limit = std::min(max_match, n - p);
        for (int q = heads[hash(p)], probes = 0; q >= 0 && probes < 8 && matches[p].len < limit;
             q = link[q], ++probes) {
            const int len = common_prefix(raw + p, raw + q, limit);
            if (len >= min_match && len > matches[p].len) matches[p] = {len, p - q};
        }
    }
}

struct Score {
    int cost = inf;
    int work = inf;
    int end = -1;
};

bool better(Score a, Score b) {
    if (a.cost != b.cost) return a.cost < b.cost;
    if (a.work != b.work) return a.work < b.work;
    return a.end > b.end;
}

Score best(Score a, Score b) { return better(a, b) ? a : b; }

Score shift(Score score, int cost, int work = 0) {
    if (score.end < 0) return score;
    return {score.cost + cost, score.work + work, score.end};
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
        int node = 256 + score.end % literal_period;
        if (!better(score, tree[node])) return;
        tree[node] = score;
        while ((node /= 2) > 0) tree[node] = best(tree[2 * node], tree[2 * node + 1]);
    }

    Score minimum(int first, int stop) const {
        Score score;
        for (first += 256, stop += 256; first < stop; first /= 2, stop /= 2) {
            if (first % 2) score = best(score, tree[first++]);
            if (stop % 2) score = best(score, tree[--stop]);
        }
        return score;
    }

private:
    Score tree[512]{};
};

struct Move {
    int previous = 0;
    int start = 0;
    int end = 0;
};

std::vector<Move> solve(const std::vector<Match>& matches, int weight, Score& total) {
    const int n = static_cast<int>(matches.size());
    std::vector<Score> costs(n + 1);
    std::vector<Move> trace(n + 1);
    costs[0] = {0, 0, 0};
    Window short_runs, medium_runs;
    Remainders long_runs;

    for (int p = 0; p <= n; ++p) {
        total = best(total, shift(costs[p], scale * (n - p)));
        short_runs.extend(shift(costs[p], -scale * p), p - 32);
        if (p >= 33) {
            const int end = p - 33;
            medium_runs.extend(shift(costs[end], -scale * end), p - 62);
        }
        if (p >= 63) {
            const int end = p - 63;
            long_runs.add(shift(costs[end], -scale * (end + end / literal_period)));
        }
        if (p == n || matches[p].len < min_match) continue;

        Score from = best(short_runs.minimum(), shift(medium_runs.minimum(), weight, 1));
        if (p >= 63) {
            // Literal extension bytes = 1 + floor((p - previous - 63) / 255).
            const int split = (p - 63) % literal_period + 1;
            const auto long_run = best(long_runs.minimum(0, split),
                                       shift(long_runs.minimum(split, literal_period), -scale));
            from = best(from, shift(long_run, scale * (1 + (p - 63) / literal_period) + 2 * weight, 2));
        }
        require(from.end >= 0, "unreachable parse");
        const auto token = shift(from, scale * (p + 4) + weight, 1);
        for (int end = p + min_match; end <= p + matches[p].len; ++end) {
            const Score candidate{token.cost, token.work, end};
            if (!better(candidate, costs[end])) continue;
            costs[end] = candidate;
            trace[end] = {from.end, p, end};
        }
    }

    std::vector<Move> moves;
    for (int end = total.end; end > 0; end = trace[end].previous) moves.push_back(trace[end]);
    std::reverse(moves.begin(), moves.end());
    return moves;
}

struct Archive {
    const char* name;
    int weight;
    Bytes bytes;
    uint64_t tokens = 0;
    uint64_t branch_units = 0;
};

void encode_block(Archive& archive, const uint8_t* raw, const std::vector<Match>& matches) {
    Score score;
    const auto moves = solve(matches, archive.weight, score);
    Bytes controls, extras, literals;
    for (const auto& move : moves) {
        const int ll = move.start - move.previous;
        const int ml = move.end - move.start;
        const int distance = matches[move.start].distance;
        append<uint32_t>(controls, std::min(ll, 63) | ((ml - min_match) << 6) | (uint32_t(distance - 64) << 12));
        if (ll >= 63) {
            const int ext = ll - 63;
            extras.insert(extras.end(), ext / 255, 255);
            extras.push_back(ext % 255);
        }
        literals.insert(literals.end(), raw + move.previous, raw + move.start);
    }
    literals.insert(literals.end(), raw + score.end, raw + matches.size());
    const size_t coded = controls.size() + extras.size() + literals.size();
    require(score.cost == static_cast<int>(coded) * scale + archive.weight * score.work, "parse cost differs from encoding");
    append<uint32_t>(archive.bytes, moves.size());
    append<uint32_t>(archive.bytes, extras.size());
    append<uint32_t>(archive.bytes, matches.size() - score.end);
    for (const auto* part : {&controls, &extras, &literals})
        archive.bytes.insert(archive.bytes.end(), part->begin(), part->end());
    archive.bytes.insert(archive.bytes.end(), 64, 0);
    archive.tokens += moves.size();
    archive.branch_units += score.work;
}
} // namespace

int main(int argc, char** argv) {
    try {
        require(argc == 4, "usage: optimal RAW STOCK_FAST8 OUTPUT_DIRECTORY");
        const Bytes raw = load(argv[1]), stock = load(argv[2]);
        require(stock.size() >= header && std::memcmp(stock.data(), "ACEPX2\0\0", 8) == 0 &&
                read<uint32_t>(stock.data() + 8) == 3 && read<uint32_t>(stock.data() + 40) == min_match &&
                read<uint64_t>(stock.data() + 12) == raw.size(), "stock fast 8 header");
        const auto block_size = read<uint32_t>(stock.data() + 20);
        const auto blocks = read<uint32_t>(stock.data() + 24);
        require(block_size && block_size <= 1u << 20 && blocks == (raw.size() + block_size - 1) / block_size,
                "stock block dimensions");
        const size_t body = header + 8ull * (blocks + 1);
        require(body <= stock.size(), "stock index size");
        const Bytes front(stock.begin(), stock.begin() + body);
        Archive variants[] = {{"optimal-bytes", 0, front}, {"optimal-branches", 1, front}};
        for (uint32_t i = 0; i < blocks; ++i) {
            const size_t begin = body + read<uint64_t>(stock.data() + header + 8ull * i);
            const size_t end = body + read<uint64_t>(stock.data() + header + 8ull * (i + 1));
            require(begin <= end && end <= stock.size(), "stock index bounds");
            const size_t pos = size_t(i) * block_size;
            std::vector<Match> matches(std::min<size_t>(raw.size() - pos, block_size));
            stock_matches(matches, stock.data() + begin, end - begin);
            find_matches(raw.data() + pos, matches);
            for (auto& variant : variants) {
                put<uint64_t>(variant.bytes, header + 8ull * i, variant.bytes.size() - body);
                encode_block(variant, raw.data() + pos, matches);
            }
        }
        for (auto& variant : variants) {
            put<uint64_t>(variant.bytes, 44, variant.bytes.size() - body);
            put<uint64_t>(variant.bytes, header + 8ull * blocks, variant.bytes.size() - body);
            std::ofstream out(std::string(argv[3]) + "/silesia-" + variant.name, std::ios::binary);
            require(bool(out.write(reinterpret_cast<const char*>(variant.bytes.data()), variant.bytes.size())), "write archive");
            std::cout << "{\"point\":\"" << variant.name << "\",\"stored_bytes\":" << variant.bytes.size()
                      << ",\"tokens\":" << variant.tokens << ",\"branch_units\":" << variant.branch_units << "}\n";
        }
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
