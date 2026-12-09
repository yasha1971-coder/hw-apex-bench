constexpr int l1_distance = 32 << 10;
constexpr int l2_working_distance = 256 << 10;

int distance_tier(int distance) {
    return (distance > l1_distance) + (distance > l2_working_distance);
}

struct Choices {
    Match legacy{};
    Match tier[3]{};

    void add(Match match) {
        if (match.len < min_match) return;
        if (match.len > legacy.len) legacy = match;
        auto& slot = tier[distance_tier(match.distance)];
        if (match.len > slot.len || (match.len == slot.len && match.distance < slot.distance))
            slot = match;
    }
};

std::vector<Choices> distance_choices(const uint8_t* raw, const std::vector<Match>& stock) {
    constexpr int hash_bits = 19;
    const int n = static_cast<int>(stock.size());
    std::vector<Choices> choices(n);
    std::vector<int> heads(1 << hash_bits, -1), link(n, -1);
    auto hash = [&](int p) {
        const uint64_t key = read<uint32_t>(raw + p) | (uint64_t(raw[p + 4]) << 32);
        return (key * UINT64_C(0x9e3779b97f4a7c15)) >> (64 - hash_bits);
    };
    for (int p = 64; p + min_match <= n; ++p) {
        auto& available = choices[p];
        available.add(stock[p]);
        const auto insertion = hash(p - 64);
        link[p - 64] = heads[insertion];
        heads[insertion] = p - 64;
        const int limit = std::min(max_match, n - p);
        for (int q = heads[hash(p)], probes = 0; q >= 0 && probes < 8; q = link[q], ++probes) {
            const int distance = p - q;
            // The hash chain visits offsets in ascending distance order.
            // Once a nearer tier reaches the limit, later tiers are dominated.
            if (available.tier[0].len == limit && available.tier[0].distance <= distance) break;
            const int length = common_prefix(raw + p, raw + q, limit);
            available.add({length, distance});
        }
    }
    return choices;
}
