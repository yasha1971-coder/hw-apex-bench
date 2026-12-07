// The build includes the pinned source with timing hooks on the legacy path.
// The prepared path uses the same block primitives and archive validators.
#include "reader.h"
#include <memory>

static thread_local Phases *legacy_phases;
static thread_local uint64_t phase_start;
static thread_local uint64_t phase_alloc_initial;
static void phase_begin() { if (legacy_phases) phase_start = now_ns(); }
static void phase_decode_begin() {
    if (legacy_phases) phase_alloc_initial = legacy_phases->allocate;
    phase_begin();
}
static void phase_end(uint64_t Phases::*field) {
    if (legacy_phases) legacy_phases->*field += now_ns() - phase_start;
}
static void phase_decode_end() {
    if (legacy_phases)
        legacy_phases->decode += now_ns() - phase_start -
                                  (legacy_phases->allocate - phase_alloc_initial);
}
static size_t legacy_zstd(void *dst, size_t cap, const void *src, size_t size);

#include "aceapex_api_profile.cpp"

extern "C" void *__real_malloc(size_t);
extern "C" void *__real_calloc(size_t, size_t);
extern "C" void __real_free(void *);

extern "C" void *__wrap_malloc(size_t size) {
    if (!legacy_phases) return __real_malloc(size);
    uint64_t start = now_ns();
    void *result = __real_malloc(size);
    legacy_phases->allocate += now_ns() - start;
    ++legacy_phases->allocations;
    return result;
}

extern "C" void *__wrap_calloc(size_t count, size_t size) {
    if (!legacy_phases) return __real_calloc(count, size);
    uint64_t start = now_ns();
    void *result = __real_calloc(count, size);
    legacy_phases->allocate += now_ns() - start;
    ++legacy_phases->allocations;
    return result;
}

extern "C" void __wrap_free(void *pointer) {
    if (!legacy_phases) { __real_free(pointer); return; }
    uint64_t start = now_ns();
    __real_free(pointer);
    legacy_phases->allocate += now_ns() - start;
}

static size_t legacy_zstd(void *dst, size_t cap, const void *src, size_t size) {
    if (!legacy_phases) return ZSTD_decompress(dst, cap, src, size);
    uint64_t start = now_ns();
    ZSTD_DCtx *ctx = ZSTD_createDCtx();
    legacy_phases->allocate += now_ns() - start;
    ++legacy_phases->allocations;
    if (!ctx) return (size_t)-ZSTD_error_memory_allocation;
    size_t result = ZSTD_decompressDCtx(ctx, dst, cap, src, size);
    start = now_ns();
    ZSTD_freeDCtx(ctx);
    legacy_phases->allocate += now_ns() - start;
    return result;
}

namespace {
struct TokenChunk {
    const uint8_t *body;
    size_t offset, raw, size;
    uint64_t entry;
};

struct Member {
    size_t raw = 0;
    uint64_t checksum = 0;
    axf_arc_t fast{};
    std::vector<AxLitChunk> literals;
    std::vector<TokenChunk> tokens[4];
    std::vector<BlockOffsets> blocks;
    size_t block_size = 0;
};

struct Index {
    explicit Index(size_t count) : members(count) {}
    std::vector<Member> members;
    size_t capacity[4]{};
};

struct Worker {
    ZSTD_DCtx *zstd = nullptr;
    std::vector<uint8_t> streams[4];
    ~Worker() { ZSTD_freeDCtx(zstd); }
};

bool tokens_prepare(const uint8_t *src, size_t raw, std::vector<TokenChunk>& out) {
    if (!raw) return true;
    // ax_stream_sizes, or ax_lit_chunks for legacy literals, validated the stream table.
    size_t chunk = fse_stream_chunk(src);
    size_t count = (raw - 1) / chunk + 1;
    const AxU64s entries{src + 8};
    const uint8_t *body = src + 8 + count * 8;
    out.reserve(count);
    for (size_t offset = 0, i = 0; i < count; ++i, offset += chunk) {
        size_t length = std::min(chunk, raw - offset);
        uint64_t entry = entries[i];
        size_t size = ax_ce_raw(entry) ? length : ax_ce_size(entry);
        if (!ax_ce_raw(entry) && !ax_ce_rans(entry) && !ax_zframes_ok(body, size)) return false;
        out.push_back({body, offset, length, size, entry});
        body += size;
    }
    return true;
}

bool prepare_main(Index& index, Member& member, const uint8_t *src, size_t size) {
    AetHeader header;
    if (size < sizeof(header)) return false;
    memcpy(&header, src, sizeof(header));
    if (memcmp(header.magic, "ACEPX2\0\0", 8) || axf_rd32(src + 8) != 2 ||
        !header.num_blocks || header.orig_size != member.raw || !ax_header_ok(header, size)) return false;
    member.block_size = header.block_size;
    const uint8_t *table = src + sizeof(header);
    const uint8_t *lit = table + header.num_blocks * sizeof(BlockOffsets);
    const uint8_t *off = lit + header.zlit_sz;
    const uint8_t *len = off + header.zoff_sz;
    const uint8_t *cmd = len + header.zlen_sz;
    AxSizes streams;
    if (!ax_stream_sizes(header, lit, off, len, cmd, streams)) return false;
    uint64_t lo[4], hi[4];
    const BlockOffsets *entries = reinterpret_cast<const BlockOffsets *>(table);
    if (!ax_span_ok(entries, 0, header.num_blocks - 1, header.num_blocks, streams,
                    header.block_size, lo, hi)) return false;
    member.blocks.resize(header.num_blocks);
    for (size_t i = 0; i < member.blocks.size(); ++i) member.blocks[i] = ax_bo(entries, i);
    size_t literal_size, chunk_size;
    int layout = ax_lit_chunks(lit, header.zlit_sz, literal_size, chunk_size, member.literals);
    if (layout < 0 || literal_size != streams.z[0] ||
        (!layout && !tokens_prepare(lit, literal_size, member.tokens[0]))) return false;
    for (const AxLitChunk& chunk : member.literals) {
        if (!chunk.raw) continue;
        if (chunk.tg && chunk.in[0] >= 1 && chunk.in[0] <= 3) {
            // This benchmark adapter accepts the stock SQLite encoder's zstd literal modes.
            // Refuse the non-zstd tagged modes, whose codec scratch differs.
            return false;
        }
        size_t tag = chunk.tg;
        if (chunk.isz <= tag || !ax_zframes_ok(chunk.in + tag, chunk.isz - tag)) return false;
    }
    const uint8_t *sources[] = {lit, off, len, cmd};
    for (size_t i = 0; i < 4; ++i) {
        if (i && !tokens_prepare(sources[i], streams.z[i], member.tokens[i])) return false;
        index.capacity[i] = std::max(index.capacity[i], (size_t)streams.z[i] + PAD);
    }
    return true;
}

bool zstd_read(Worker& worker, const uint8_t *body, size_t size, uint8_t *dst, size_t raw) {
    size_t result = ZSTD_decompressDCtx(worker.zstd, dst, raw, body, size);
    return !ZSTD_isError(result) && result == raw;
}

bool decode_member(const Member& member, Worker& worker, uint8_t *out) {
    if (member.fast.nb) {
        for (uint32_t i = 0; i < member.fast.nb; ++i) {
            if (!axf_dec_block_of(&member.fast, i, out + (size_t)i * member.fast.bs)) return false;
        }
        return true;
    }
    for (const AxLitChunk& chunk : member.literals) {
        size_t tag = chunk.tg;
        if (chunk.raw && !zstd_read(worker, chunk.in + tag, chunk.isz - tag,
                                    worker.streams[0].data() + chunk.off, chunk.raw)) return false;
    }
    for (size_t i = 0; i < 4; ++i) {
        for (const TokenChunk& chunk : member.tokens[i]) {
            uint8_t *dst = worker.streams[i].data() + chunk.offset;
            if (ax_ce_raw(chunk.entry)) memcpy(dst, chunk.body, chunk.raw);
            else if (ax_ce_rans(chunk.entry)) {
                if (axr_decode(chunk.body, chunk.size, dst, chunk.raw)) return false;
            } else if (!zstd_read(worker, chunk.body, chunk.size, dst, chunk.raw)) return false;
        }
    }
    for (size_t i = 0; i < member.blocks.size(); ++i) {
        const BlockOffsets& b = member.blocks[i];
        size_t start = i * member.block_size;
        if (!decompress_streams(out + start, std::min(member.block_size, member.raw - start),
            worker.streams[0].data() + b.lit_off, b.lit_sz,
            worker.streams[1].data() + b.off_off, b.off_sz,
            worker.streams[2].data() + b.len_off, b.len_sz,
            worker.streams[3].data() + b.cmd_off, b.cmd_sz)) return false;
    }
    return true;
}
}

void *ace_index(size_t count) {
    try { return new Index(count); } catch (...) { return nullptr; }
}

void ace_index_free(void *index) { delete static_cast<Index *>(index); }

int ace_prepare(void *state, size_t i, const uint8_t *src, size_t size, size_t raw) {
    Index& index = *static_cast<Index *>(state);
    Member& member = index.members[i];
    if (size < 36 || !raw || raw > BLOCK) return -1;
    member.raw = raw;
    member.checksum = axf_rd64(src + 28);
    try {
        if (axf_is_v3(src, size))
            return axf_open(src, size, &member.fast) == 0 && member.fast.orig == raw ? 0 : -1;
        return prepare_main(index, member, src, size) ? 0 : -1;
    } catch (...) { return -1; }
}

void *ace_worker(void *state) {
    try {
        auto worker = std::make_unique<Worker>();
        const Index& index = *static_cast<Index *>(state);
        if (index.capacity[0] && !(worker->zstd = ZSTD_createDCtx())) return nullptr;
        for (size_t i = 0; i < 4; ++i) worker->streams[i].resize(index.capacity[i]);
        return worker.release();
    } catch (...) { return nullptr; }
}

void ace_worker_free(void *worker) { delete static_cast<Worker *>(worker); }

int ace_read_block(const void *state, void *scratch, size_t i, uint8_t *block, Phases *phases) {
    const Member& member = static_cast<const Index *>(state)->members[i];
    uint64_t start = phases ? now_ns() : 0;
    uint64_t before = phases ? phases->allocate : 0;
    legacy_phases = phases;
    bool decoded = decode_member(member, *static_cast<Worker *>(scratch), block);
    legacy_phases = nullptr;
    if (phases) phases->decode += now_ns() - start - (phases->allocate - before);
    if (!decoded) return -1;
    start = phases ? now_ns() : 0;
    bool ok = XXH3_64bits(block, member.raw) == member.checksum;
    if (phases) phases->verify += now_ns() - start;
    return ok ? 0 : -1;
}

int ace_read_legacy(const uint8_t *src, size_t size, uint8_t *output,
                    size_t within, size_t count, Phases *phases) {
    legacy_phases = phases;
    int64_t result = aceapex_decompress_region(src, size, output, count, within, count);
    legacy_phases = nullptr;
    return result == (int64_t)count ? 0 : -1;
}
