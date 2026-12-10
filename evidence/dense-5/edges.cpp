#include "heavy.h"

#include <iostream>
#include <stdexcept>
#include <vector>

namespace {

using Bytes = std::vector<uint8_t>;
using namespace heavy_probe;

void require(bool valid, const char* error) {
    if (!valid) throw std::runtime_error(error);
}

void append(Bytes& wire, uint64_t value, unsigned bytes) {
    for (unsigned i = 0; i < bytes; ++i) wire.push_back(uint8_t(value >> (8 * i)));
}

unsigned find(const std::array<Entry, 256>& table, unsigned width, bool repeat, bool literal_only) {
    for (unsigned i = 0; i < table.size(); ++i) {
        const auto e = table[i];
        if (e.offset_width == width && e.repeat == repeat &&
            (literal_only ? e.literals == 32 && !e.length : e.literals >= 1 && e.literals <= 16 && e.length && e.length <= 32)) return i;
    }
    throw std::runtime_error("fixture lacks table entry");
}

struct Block {
    Bytes commands, offsets, literals;
    size_t decoded = 0;

    void push(const std::array<Entry, 256>& table, unsigned command, unsigned wire = 0) {
        const auto e = table[command];
        commands.push_back(uint8_t(command));
        append(offsets, wire, e.offset_width);
        literals.insert(literals.end(), e.literals, 0xc3);
        decoded += e.literals + e.length;
    }

    void tail(unsigned n) {
        literals.insert(literals.end(), n, 0xc3);
        decoded += n;
    }

    void serialize(Bytes& wire) const {
        require(commands.size() <= 0xffffff && offsets.size() <= 0xffffff && literals.size() <= 0xffffff,
                "fixture stream exceeds its 24-bit field");
        append(wire, commands.size(), 3);
        append(wire, offsets.size(), 3);
        append(wire, literals.size(), 3);
        for (const auto* part : {&commands, &offsets, &literals}) wire.insert(wire.end(), part->begin(), part->end());
    }
};

void verify(const Bytes& archive, size_t length) {
    Bytes buffer(length + 128, 0x72);
    require(decode(archive.data(), archive.size(), buffer.data() + 64, length), "valid Heavy archive rejected");
    require(std::all_of(buffer.begin() + 64, buffer.end() - 64, [](auto b) { return b == 0xc3; }), "decoded bytes differ");
    require(std::all_of(buffer.begin(), buffer.begin() + 64, [](auto b) { return b == 0x72; }) &&
            std::all_of(buffer.end() - 64, buffer.end(), [](auto b) { return b == 0x72; }), "output canary");
}

void fixtures() {
    for (const auto flags : {1u, 5u}) {
        const auto& table = flags == 1 ? book_a : book_s;
        for (const unsigned size : {0, 1, 31, 32}) {
            Bytes raw;
            append(raw, size, 7);
            raw.push_back(flags);
            raw.insert(raw.end(), size, 0xc3);
            verify(raw, size);
        }
        Block first, second;
        const unsigned literal = find(table, 0, false, true);
        const unsigned repeat = find(table, 0, true, false);
        const unsigned width = flags == 1 ? 3 : 2;
        const unsigned explicit_command = find(table, width, false, false);
        first.push(table, literal);
        first.push(table, literal);
        for (unsigned i = 0; i < 64; ++i) first.push(table, explicit_command);
        first.tail(12);
        second.push(table, repeat);
        for (unsigned i = 0; i < 64; ++i) second.push(table, explicit_command, 1);
        const auto longest = std::find_if(table.begin(), table.end(), [](Entry e) { return e.repeat && e.length == 65536; });
        require(longest != table.end(), "fixture lacks long repeat");
        second.push(table, static_cast<unsigned>(longest - table.begin()));
        second.push(table, find(table, 1, false, false));
        second.tail(32);
        Bytes wire;
        const size_t raw = first.decoded + second.decoded;
        append(wire, raw, 7);
        wire.push_back(flags);
        first.serialize(wire);
        second.serialize(wire);
        verify(wire, raw);
        Bytes restored(raw);
        for (const size_t size : {size_t(0), size_t(8), wire.size() - 1}) {
            require(!decode(wire.data(), size, restored.data(), raw), "truncation accepted");
        }
        auto bad = wire;
        bad[7] = 0x09;
        require(!decode(bad.data(), bad.size(), restored.data(), raw), "bad codebook accepted");
        bad = wire;
        bad[17] = uint8_t(repeat);
        require(!decode(bad.data(), bad.size(), restored.data(), raw), "first repeat accepted");
        bad = wire;
        bad[17 + first.commands.size()] = 255;
        require(!decode(bad.data(), bad.size(), restored.data(), raw), "out-of-history distance accepted");
    }
}

void full_history_fixture() {
    constexpr unsigned flags = 1;
    const auto& table = book_a;
    const auto largest_literal = std::find_if(table.begin(), table.end(), [](Entry e) { return e.literals == 32768; });
    require(largest_literal != table.end(), "fixture lacks large literal record");
    Block prefix, bridge, body;
    for (unsigned i = 0; i < 511; ++i) prefix.push(table, static_cast<unsigned>(largest_literal - table.begin()));
    for (unsigned i = 0; i < 2; ++i) bridge.push(table, static_cast<unsigned>(largest_literal - table.begin()));
    const auto far = find(table, 3, false, false);
    const auto repeat = find(table, 0, true, false);
    const auto literal = find(table, 0, false, true);
    for (unsigned i = 0; i < 16; ++i) body.push(table, far, 0xffffff);
    body.push(table, literal);
    for (unsigned i = 0; i < 64; ++i) {
        body.push(table, far, 0xffffff);
        body.push(table, repeat);
    }
    body.tail(32);
    Bytes wire;
    const auto size = prefix.decoded + bridge.decoded + body.decoded;
    append(wire, size, 7);
    wire.push_back(flags);
    prefix.serialize(wire);
    bridge.serialize(wire);
    body.serialize(wire);
    verify(Bytes(wire.begin(), wire.end()), size);
}

} // namespace

int main() {
    try {
        fixtures();
        full_history_fixture();
        std::cout << "A/S tables, small streams, grouped copies, cross-block repeat, maximum distance, tails and negative controls: PASS\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
