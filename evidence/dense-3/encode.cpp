#include "fixed.h"
#include "parse-fixed.inc"

namespace {

struct Packed {
    Bytes bytes;
    uint64_t commands = 0, escapes = 0;
};

Packed pack_fixed(const Bytes& raw, const std::vector<Plan>& plans, unsigned window) {
    std::array<uint32_t, 8192> counts{};
    for (const auto& frame : plans) {
        unsigned last = 0;
        for (const auto token : frame.tokens) {
            ++counts[describe(token, last)];
            if (token.length) last = token.distance;
        }
    }
    std::vector<uint16_t> alphabet;
    for (size_t i = 0; i < counts.size(); ++i) if (counts[i]) alphabet.push_back(static_cast<uint16_t>(i));
    std::sort(alphabet.begin(), alphabet.end(), [&](uint16_t a, uint16_t b) {
        return counts[a] != counts[b] ? counts[a] > counts[b] : a < b;
    });
    if (alphabet.size() > dense1::escape) alphabet.resize(dense1::escape);
    std::array<uint8_t, 8192> code{};
    code.fill(dense1::escape);
    for (size_t i = 0; i < alphabet.size(); ++i) code[alphabet[i]] = static_cast<uint8_t>(i);

    Packed result;
    auto& bytes = result.bytes;
    bytes.insert(bytes.end(), dense3::magic, dense3::magic + sizeof(dense3::magic));
    append<uint64_t>(bytes, raw.size());
    append<uint32_t>(bytes, window);
    append<uint32_t>(bytes, plans.size());
    alphabet.resize(dense1::escape);
    for (const auto value : alphabet) append(bytes, value);
    size_t position = 0;
    for (const auto& frame : plans) {
        const size_t begin = position;
        unsigned last = 0;
        Bytes commands, escapes, highs, literals;
        for (const auto token : frame.tokens) {
            const uint16_t descriptor = describe(token, last);
            const unsigned width = descriptor >> 11;
            const unsigned wire = width ? token.distance - dense1::min_distance : 0;
            commands.push_back(code[descriptor]);
            commands.push_back(static_cast<uint8_t>(wire));
            if (code[descriptor] == dense1::escape) {
                append(escapes, descriptor);
                ++result.escapes;
            }
            ++result.commands;
            require(position + token.literals + token.length <= raw.size(), "token output bound");
            literals.insert(literals.end(), raw.begin() + position, raw.begin() + position + token.literals);
            position += token.literals;
            if (token.length) {
                require(token.distance >= dense1::min_distance && token.distance <= window &&
                        token.distance <= position - begin, "distance bound");
                require(matched(raw.data() + position, raw.data() + position - token.distance, token.length) == token.length,
                        "match source differs");
                for (unsigned i = 1; i < width; ++i) highs.push_back(static_cast<uint8_t>(wire >> (8 * i)));
                position += token.length;
                last = token.distance;
            }
        }
        require(position - begin == frame.size, "frame output size");
        append<uint32_t>(bytes, frame.size);
        append<uint32_t>(bytes, commands.size());
        append<uint32_t>(bytes, escapes.size());
        append<uint32_t>(bytes, highs.size());
        append<uint32_t>(bytes, literals.size());
        bytes.insert(bytes.end(), commands.begin(), commands.end());
        bytes.insert(bytes.end(), dense3::command_pad, 0);
        bytes.insert(bytes.end(), escapes.begin(), escapes.end());
        bytes.insert(bytes.end(), highs.begin(), highs.end());
        bytes.insert(bytes.end(), dense3::offset_pad, 0);
        bytes.insert(bytes.end(), literals.begin(), literals.end());
        bytes.insert(bytes.end(), dense3::literal_pad, 0);
    }
    require(position == raw.size(), "archive output size");
    return result;
}

std::vector<Plan> transcode(const Bytes& raw, const Bytes& previous) {
    Bytes restored(raw.size());
    require(dense1::decode(previous.data(), previous.size(), restored.data(), restored.size()) && restored == raw,
            "dense-1 round trip");
    const auto* input = previous.data();
    const unsigned frames = read<uint32_t>(input + 20);
    std::vector<Plan> plans;
    size_t position = dense1::header;
    for (unsigned i = 0; i < frames; ++i) {
        const unsigned size = read<uint32_t>(input + position);
        const unsigned commands = read<uint32_t>(input + position + 4);
        const unsigned offsets = read<uint32_t>(input + position + 8);
        const unsigned literals = read<uint32_t>(input + position + 12);
        position += dense1::frame_header;
        const auto* command = input + position;
        const auto* offset = command + commands;
        const auto* high_end = offset + offsets;
        unsigned last = 0;
        plans.push_back({size, {}});
        while (command < input + position + commands) {
            const unsigned code = *command++;
            uint16_t descriptor;
            if (code == dense1::escape) {
                descriptor = read<uint16_t>(command);
                command += 2;
            } else {
                descriptor = read<uint16_t>(input + 24 + 2 * code);
            }
            const auto e = dense1::entry(descriptor);
            if (e.bytes) last = (read<uint32_t>(offset) & e.mask) + dense1::min_distance;
            offset += e.bytes;
            plans.back().tokens.push_back({e.length ? last : 0, e.literals, e.length});
        }
        require(offset == high_end, "transcoded offsets");
        position += size_t(commands) + offsets + literals + dense1::offset_pad + dense1::literal_pad;
    }
    return plans;
}

std::vector<Plan> reprice(const Bytes& raw, unsigned window, int penalty) {
    std::vector<Plan> plans;
    for (size_t position = 0; position < raw.size();) {
        const unsigned size = static_cast<unsigned>(std::min<size_t>(dense1::max_frame, raw.size() - position));
        plans.push_back(parse_frame(raw.data() + position, size, window, penalty));
        position += size;
        std::cerr << "input " << position << '/' << raw.size() << '\n';
    }
    return plans;
}

Bytes load(const char* path) {
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    require(bool(file) && file.tellg() >= 0, "open file");
    Bytes bytes(static_cast<size_t>(file.tellg()));
    file.seekg(0);
    if (!bytes.empty()) require(bool(file.read(reinterpret_cast<char*>(bytes.data()), bytes.size())), "read file");
    return bytes;
}

void verify(const Bytes& raw, const Bytes& archive) {
    Bytes guarded(raw.size() + 128, 0xa7);
    auto* output = guarded.data() + 64;
    require(dense3::decode(archive.data(), archive.size(), output, raw.size()), "fixed decode failed");
    require(std::equal(raw.begin(), raw.end(), output), "fixed decode differs");
    require(std::all_of(guarded.begin(), guarded.begin() + 64, [](uint8_t b) { return b == 0xa7; }) &&
            std::all_of(guarded.end() - 64, guarded.end(), [](uint8_t b) { return b == 0xa7; }), "output canary");
}

void edges() {
    for (unsigned size : {0, 1, 15, 16, 31, 32, 33, 63, 64, 65, 191, 192, 193, 257, 1057, 8192}) {
        Bytes raw(size);
        for (unsigned i = 0; i < size; ++i) raw[i] = (i * 13 + i % 32) & 255;
        const auto archive = pack_fixed(raw, reprice(raw, 1u << 20, 0), 1u << 20).bytes;
        verify(raw, archive);
        require(!dense3::decode(archive.data(), archive.size() - 1, raw.data(), raw.size()), "truncation accepted");
    }
    constexpr unsigned window = 1u << 20;
    Plan plan{60 + 32 * (15 + 32), {}};
    const Bytes raw(plan.size, 0x41);
    for (unsigned i = 0; i < 4; ++i) plan.tokens.push_back({0, 15, 0});
    for (unsigned i = 0; i < 32; ++i) plan.tokens.push_back({64 + i % 2, 15, 32});
    auto archive = pack_fixed(raw, {plan}, window).bytes;
    verify(raw, archive);
    auto* commands = archive.data() + dense1::header + dense3::frame_header;
    commands[9] = 255;
    Bytes output(raw.size());
    require(!dense3::decode(archive.data(), archive.size(), output.data(), output.size()), "source before frame accepted");
    commands[9] = 32;
    const uint16_t repeat = descriptor(15, 32, 0);
    std::memcpy(archive.data() + 24 + 2 * commands[8], &repeat, sizeof(repeat));
    require(!dense3::decode(archive.data(), archive.size(), output.data(), output.size()), "first repeat accepted");
    for (const unsigned limit : {1u << 20, 4u << 20, 16u << 20}) {
        const Bytes patterned(limit + 96, 0x41);
        Plan wide{static_cast<unsigned>(patterned.size()), {}};
        for (unsigned pos = 0; pos < limit;) {
            const unsigned length = std::min(15u, limit - pos);
            wide.tokens.push_back({0, static_cast<uint8_t>(length), 0});
            pos += length;
        }
        wide.tokens.push_back({limit, 0, 32});
        wide.tokens.push_back({limit, 0, 64});
        verify(patterned, pack_fixed(patterned, {wide}, limit).bytes);
    }
    std::cout << "16 sizes, three window limits, truncation, invalid history, initial repeat and canaries: PASS\n";
}

} // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string(argv[1]) == "--edges") {
            edges();
            return 0;
        }
        if (argc != 5 && argc != 6) return 2;
        const auto mode = std::string(argv[1]);
        const auto raw = load(argv[2]);
        std::vector<Plan> plans;
        unsigned window;
        if (mode == "transcode" && argc == 5) {
            const auto previous = load(argv[4]);
            plans = transcode(raw, previous);
            window = read<uint32_t>(previous.data() + 16);
        } else if (mode == "reprice" && argc == 6) {
            const auto window_mib = std::stoi(argv[4]);
            require(window_mib == 1 || window_mib == 4 || window_mib == 16, "window size");
            window = window_mib << 20;
            const auto penalty = std::stoi(argv[5]);
            require(penalty >= 0 && penalty <= 2, "penalty");
            plans = reprice(raw, window, penalty);
        } else {
            return 2;
        }
        const auto result = pack_fixed(raw, plans, window);
        verify(raw, result.bytes);
        std::ofstream file(argv[3], std::ios::binary);
        require(bool(file.write(reinterpret_cast<const char*>(result.bytes.data()), result.bytes.size())), "write archive");
        std::cout << "{\"bytes\":" << result.bytes.size() << ",\"tokens\":" << result.commands
                  << ",\"escapes\":" << result.escapes << ",\"byte_equal\":true}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
