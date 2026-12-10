#include "dense.h"

#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

namespace {
using namespace dense1;
constexpr int scale = 60;
constexpr int segment = 1 << 20;
constexpr unsigned hash_bits = 22;
constexpr unsigned chain_limit = 64;

struct Token {
    unsigned distance;
    uint8_t literals, length;
};

struct Plan {
    unsigned size;
    std::vector<Token> tokens;
};

void require(bool valid, const char* message) {
    if (!valid) throw std::runtime_error(message);
}

unsigned matched(const uint8_t* a, const uint8_t* b, unsigned limit) {
    unsigned n = 0;
    for (; n + 8 <= limit; n += 8) {
        const uint64_t delta = read<uint64_t>(a + n) ^ read<uint64_t>(b + n);
        if (delta) return n + std::countr_zero(delta) / 8;
    }
    while (n < limit && a[n] == b[n]) ++n;
    return n;
}

unsigned hash(const uint8_t* p) { return (read<uint32_t>(p) * 2654435761u) >> (32 - hash_bits); }

int score(unsigned distance, int penalty, bool repeats) {
    const int tier = (distance > (32u << 10)) + (distance > (256u << 10)) + (distance > (1u << 20));
    return scale * (1 + penalty + (repeats ? 0 : width(distance))) + (scale / 4) * penalty * tier;
}

struct Step {
    unsigned length = 0, distance = 0;
};

// A forward DP as in the TRINITY evaluator, with one retained repeat
// distance per position. The hash window persists across DP segments.
Plan parse_frame(const uint8_t* input, unsigned size, unsigned window, int penalty) {
    Plan plan{size, {}};
    std::vector<int> head(1u << hash_bits, -1), link(window, -1);
    std::vector<int> cost;
    std::vector<unsigned> repeat;
    std::vector<Step> trace, reverse;
    unsigned last = 0;
    for (unsigned begin = 0; begin < size; begin += segment) {
        const unsigned count = std::min<unsigned>(segment, size - begin);
        cost.assign(count + 1, std::numeric_limits<int>::max() / 2);
        repeat.assign(count + 1, 0);
        trace.assign(count + 1, {});
        cost[0] = 0;
        repeat[0] = last;
        for (unsigned i = 0; i < count; ++i) {
            const unsigned p = begin + i;
            if (p >= min_distance) {
                const unsigned source = p - min_distance;
                const unsigned h = hash(input + source);
                link[source & (window - 1)] = head[h];
                head[h] = static_cast<int>(source);
            }
            const int literal_price = cost[i] + scale + scale / 15;
            if (literal_price < cost[i + 1]) {
                cost[i + 1] = literal_price;
                trace[i + 1] = {};
                repeat[i + 1] = repeat[i];
            }
            const unsigned limit = std::min<unsigned>(64, count - i);
            if (p < min_distance || limit < 4) continue;
            const auto relax = [&](unsigned lo, unsigned hi, unsigned distance, bool repeats) {
                if (hi < lo) return;
                const int price = cost[i] + score(distance, penalty, repeats);
                for (unsigned len = lo; len <= hi; ++len) {
                    const unsigned end = i + len;
                    if (price < cost[end]) {
                        cost[end] = price;
                        repeat[end] = distance;
                        trace[end] = {len, distance};
                    }
                }
            };
            const unsigned d = repeat[i];
            if (d) relax(4, matched(input + p, input + p - d, limit), d, true);
            unsigned covered = 3;
            unsigned probes = 0;
            const uint32_t key = read<uint32_t>(input + p);
            for (int j = head[hash(input + p)]; j >= 0 && probes < chain_limit;
                    j = link[static_cast<unsigned>(j) & (window - 1)], ++probes) {
                const unsigned distance = p - static_cast<unsigned>(j);
                if (distance > window) break;
                if (read<uint32_t>(input + j) != key) continue;
                const unsigned size = matched(input + p, input + j, limit);
                if (size > covered) {
                    relax(covered + 1, size, distance, distance == d);
                    covered = size;
                    if (size == limit) break;
                }
            }
        }

        reverse.clear();
        for (unsigned end = count; end; ) {
            const Step step = trace[end];
            reverse.push_back(step);
            end -= std::max(1u, step.length);
        }
        unsigned literals = 0;
        for (auto it = reverse.rbegin(); it != reverse.rend(); ++it) {
            if (!it->length) {
                if (literals == 15) {
                    plan.tokens.push_back({0, 15, 0});
                    literals = 0;
                }
                ++literals;
                continue;
            }
            plan.tokens.push_back({it->distance, static_cast<uint8_t>(literals), static_cast<uint8_t>(it->length)});
            literals = 0;
        }
        if (literals) plan.tokens.push_back({0, static_cast<uint8_t>(literals), 0});
        last = repeat[count];
    }
    return plan;
}

uint16_t describe(Token token, unsigned last) {
    const unsigned bytes = token.length && token.distance != last ? width(token.distance) : 0;
    return descriptor(token.literals, token.length, bytes);
}

struct Encoded {
    Bytes bytes;
    uint64_t tokens = 0, escapes = 0, offsets = 0, literals = 0;
};

Encoded pack(const Bytes& raw, const std::vector<Plan>& plans, unsigned window) {
    std::array<uint32_t, 8192> counts{};
    for (const auto& frame : plans) {
        unsigned last = 0;
        for (const Token token : frame.tokens) {
            ++counts[describe(token, last)];
            if (token.length) last = token.distance;
        }
    }
    std::vector<uint16_t> alphabet;
    for (unsigned i = 0; i < counts.size(); ++i) if (counts[i]) alphabet.push_back(i);
    std::sort(alphabet.begin(), alphabet.end(), [&](uint16_t a, uint16_t b) {
        return counts[a] == counts[b] ? a < b : counts[a] > counts[b];
    });
    if (alphabet.size() > escape) alphabet.resize(escape);
    std::array<uint8_t, 8192> code{};
    code.fill(escape);
    for (size_t i = 0; i < alphabet.size(); ++i) code[alphabet[i]] = static_cast<uint8_t>(i);

    Encoded result;
    auto& bytes = result.bytes;
    bytes.insert(bytes.end(), magic, magic + sizeof(magic));
    append<uint64_t>(bytes, raw.size());
    append<uint32_t>(bytes, window);
    append<uint32_t>(bytes, plans.size());
    alphabet.resize(escape);
    for (uint16_t value : alphabet) append(bytes, value);
    size_t pos = 0;
    for (const auto& frame : plans) {
        unsigned last = 0;
        const size_t begin = pos;
        Bytes cmd, offsets, literals;
        for (const Token token : frame.tokens) {
            const uint16_t desc = describe(token, last);
            cmd.push_back(code[desc]);
            if (code[desc] == escape) {
                append(cmd, desc);
                ++result.escapes;
            }
            ++result.tokens;
            require(pos + token.literals + token.length <= raw.size(), "token output bounds");
            literals.insert(literals.end(), raw.begin() + pos, raw.begin() + pos + token.literals);
            pos += token.literals;
            if (token.length) {
                require(token.distance >= min_distance && token.distance <= window && token.distance <= pos - begin,
                        "match distance");
                require(matched(raw.data() + pos, raw.data() + pos - token.distance, token.length) == token.length,
                        "match source mismatch");
                const unsigned wire = token.distance - min_distance;
                for (unsigned i = 0; i < desc >> 11; ++i) offsets.push_back(wire >> (8 * i));
                pos += token.length;
                last = token.distance;
            }
        }
        require(pos - begin == frame.size, "frame output size");
        result.offsets += offsets.size();
        result.literals += literals.size();
        append<uint32_t>(bytes, frame.size);
        append<uint32_t>(bytes, cmd.size());
        append<uint32_t>(bytes, offsets.size());
        append<uint32_t>(bytes, literals.size());
        bytes.insert(bytes.end(), cmd.begin(), cmd.end());
        bytes.insert(bytes.end(), offsets.begin(), offsets.end());
        bytes.insert(bytes.end(), offset_pad, 0);
        bytes.insert(bytes.end(), literals.begin(), literals.end());
        bytes.insert(bytes.end(), literal_pad, 0);
    }
    require(pos == raw.size(), "archive output size");
    return result;
}

Encoded encode(const Bytes& raw, unsigned window, int penalty) {
    std::vector<Plan> plans;
    for (size_t pos = 0; pos < raw.size(); pos += max_frame) {
        const unsigned size = std::min<size_t>(max_frame, raw.size() - pos);
        plans.push_back(parse_frame(raw.data() + pos, size, window, penalty));
        std::cerr << "input " << pos + size << "/" << raw.size() << "\n";
    }
    return pack(raw, plans, window);
}

void verify(const Bytes& raw, const Bytes& archive) {
    Bytes output(raw.size() + 64, 0xa5);
    require(decode(archive.data(), archive.size(), output.data(), raw.size()), "decode rejected archive");
    require(std::equal(raw.begin(), raw.end(), output.begin()), "round-trip byte mismatch");
    require(std::all_of(output.begin() + raw.size(), output.end(), [](auto x) { return x == 0xa5; }),
            "output guard overwritten");
}

void self_test() {
    for (const unsigned size : {0, 1, 15, 16, 31, 32, 33, 63, 64, 65, 257, 1057}) {
        Bytes raw(size);
        for (unsigned i = 0; i < size; ++i) raw[i] = (i * 13 + i % 32) & 255;
        auto archive = encode(raw, 1u << 20, 1).bytes;
        verify(raw, archive);
        Bytes output(size);
        require(!decode(archive.data(), archive.size() - 1, output.data(), size), "truncated archive accepted");
    }
    for (unsigned window : {1u << 20, 4u << 20, 16u << 20}) {
        Bytes raw(window + 64);
        for (unsigned i = 0; i < raw.size(); ++i) raw[i] = i & 255;
        Plan fixture{static_cast<unsigned>(raw.size()), {}};
        for (unsigned p = 0; p < window; ) {
            const unsigned n = std::min(15u, window - p);
            fixture.tokens.push_back({0, static_cast<uint8_t>(n), 0});
            p += n;
        }
        fixture.tokens.push_back({window, 0, 32});
        fixture.tokens.push_back({window, 0, 32});
        verify(raw, pack(raw, {fixture}, window).bytes);
        std::cout << "distance " << window << " and repeat after explicit: PASS\n";
    }
    Bytes raw(97);
    for (size_t p = 0; p < raw.size(); ++p) raw[p] = (p < 48 ? p : p - 48) & 31;
    Plan a{48, {{0, 15, 0}, {0, 15, 0}, {32, 2, 16}}};
    Plan b{49, {{0, 15, 0}, {0, 15, 0}, {32, 2, 17}}};
    auto archive = pack(raw, {a, b}, 1u << 20).bytes;
    verify(raw, archive);
    for (unsigned i = 0; i < escape; ++i) {
        if (read<uint16_t>(archive.data() + 24 + i * 2) == descriptor(2, 17, 1)) {
            const auto bad = descriptor(2, 17, 0);
            std::memcpy(archive.data() + 24 + i * 2, &bad, sizeof(bad));
            break;
        }
    }
    Bytes output(raw.size());
    require(!decode(archive.data(), archive.size(), output.data(), output.size()), "first repeat of frame accepted");
    std::cout << "first repeat of new frame rejected, tails and canaries: PASS\n";
}

Bytes load(const char* path) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    require(bool(input), "open input");
    const auto size = input.tellg();
    require(size >= 0, "input size");
    Bytes raw(static_cast<size_t>(size));
    input.seekg(0);
    if (size) require(bool(input.read(reinterpret_cast<char*>(raw.data()), size)), "read input");
    return raw;
}
}

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string(argv[1]) == "--self-test") {
            self_test();
            return 0;
        }
        require(argc == 5, "usage: dense-encode RAW ARCHIVE WINDOW_MIB PENALTY");
        const unsigned window = std::stoi(argv[3]);
        const int penalty = std::stoi(argv[4]);
        require((window == 1 || window == 4 || window == 16) && penalty >= 0 && penalty <= 2, "parameters");
        const auto raw = load(argv[1]);
        const auto result = encode(raw, window << 20, penalty);
        verify(raw, result.bytes);
        std::ofstream output(argv[2], std::ios::binary);
        require(bool(output.write(reinterpret_cast<const char*>(result.bytes.data()), result.bytes.size())),
                "write archive");
        std::cout << "{\"bytes\":" << result.bytes.size() << ",\"tokens\":" << result.tokens
                  << ",\"escapes\":" << result.escapes << ",\"offset_bytes\":" << result.offsets
                  << ",\"literal_bytes\":" << result.literals << ",\"window_mib\":" << window
                  << ",\"penalty\":" << penalty << ",\"byte_equal\":true}\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return 1;
    }
}
