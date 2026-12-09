"""Apply the distance tier and trace changes to the frozen step 9 parser."""

from pathlib import Path
import sys


original, generated = map(Path, sys.argv[1:])
source = original.read_text()
begin = source.index("void find_matches(")
end = source.index("struct Score", begin)
source = source[:begin] + '#include "distance_choices.h"\n\n' + source[end:]

for before, after in (
    (
        "    int end = 0;\n};\n\nstd::vector<Move> solve(const std::vector<Match>& matches, int weight, Score& total)",
        "    int end = 0;\n    int distance = 0;\n};\n\n"
        "std::vector<Move> solve(const std::vector<Choices>& matches, int weight, int penalty, Score& total)",
    ),
    ("matches[p].len < min_match", "matches[p].legacy.len < min_match"),
    (
        """        const auto token = shift(from, scale * (p + 4) + weight, 1);
        for (int end = p + min_match; end <= p + matches[p].len; ++end) {
            const Score candidate{token.cost, token.work, end};
            if (!better(candidate, costs[end])) continue;
            costs[end] = candidate;
            trace[end] = {from.end, p, end};
        }""",
        """        const auto token = shift(from, scale * (p + 4) + weight, 1);
        int covered = min_match - 1;
        auto offer = [&](Match choice, int tier) {
            for (int length = covered + 1; length <= choice.len; ++length) {
                const int end = p + length;
                const Score candidate{token.cost + penalty * tier, token.work, end};
                if (!better(candidate, costs[end])) continue;
                costs[end] = candidate;
                trace[end] = {from.end, p, end, choice.distance};
            }
            covered = std::max(covered, choice.len);
        };
        if (penalty == 0) offer(matches[p].legacy, 0);
        else for (int tier = 0; tier < 3; ++tier) offer(matches[p].tier[tier], tier);""",
    ),
    (
        "    int weight;\n    Bytes bytes;",
        "    int weight;\n    int penalty;\n    Bytes bytes;",
    ),
    (
        "    uint64_t quartets = 0;",
        "    uint64_t quartets = 0;\n    uint64_t distances[3]{};\n    uint64_t match_bytes[3]{};",
    ),
    (
        """void encode_block(Archive& archive, const uint8_t* raw, const std::vector<Match>& matches) {
    Score score;
    const auto moves = solve(matches, archive.weight, score);""",
        """void encode_block(Archive& archive, const uint8_t* raw, const std::vector<Choices>& matches) {
    Score score;
    const auto moves = solve(matches, archive.weight, archive.penalty, score);
    int distance_units = 0;""",
    ),
    (
        "        const int distance = matches[move.start].distance;",
        """        const int distance = move.distance;
        const int tier = distance_tier(distance);
        ++archive.distances[tier];
        archive.match_bytes[tier] += ml;
        distance_units += tier;""",
    ),
    (
        "archive.weight * score.work, \"parse cost differs from encoding\"",
        "archive.weight * score.work + archive.penalty * distance_units, \"parse cost differs from encoding\"",
    ),
    (
        '        Archive variants[] = {{"paired-w0", 0, front}, {"paired-w2", 2, front}, {"paired-w4", 4, front}, {"paired-w8", 8, front}};',
        '        Archive variants[] = {{"distance-0", 4, 0, front}, {"distance-1", 4, 1, front},\n'
        '                              {"distance-2", 4, 2, front}, {"distance-4", 4, 4, front}, {"distance-8", 4, 8, front}};',
    ),
    (
        """            std::vector<Match> matches(std::min<size_t>(raw.size() - pos, block_size));
            stock_matches(matches, stock.data() + begin, end - begin);
            find_matches(raw.data() + pos, matches);""",
        """            std::vector<Match> stock_matches_at(std::min<size_t>(raw.size() - pos, block_size));
            stock_matches(stock_matches_at, stock.data() + begin, end - begin);
            const auto matches = distance_choices(raw.data() + pos, stock_matches_at);""",
    ),
    (
        '<< ",\\"quartets\\":" << variant.quartets << "}\\n";',
        '<< ",\\"quartets\\":" << variant.quartets'
        '\n                      << ",\\"penalty_units\\":" << variant.penalty'
        '\n                      << ",\\"distance_tokens\\":[" << variant.distances[0] << "," << variant.distances[1] << "," << variant.distances[2] << "]"'
        '\n                      << ",\\"distance_match_bytes\\":[" << variant.match_bytes[0] << "," << variant.match_bytes[1] << "," << variant.match_bytes[2] << "]}\\n";',
    ),
):
    if source.count(before) != 1:
        raise ValueError(f"step 9 source anchor differs: {before}")
    source = source.replace(before, after)
generated.write_text(source)
