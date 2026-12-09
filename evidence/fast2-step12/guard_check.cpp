#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <vector>

#include <sys/mman.h>
#include <unistd.h>

bool group2_decode(const uint8_t*, size_t, uint8_t*, size_t);
bool group4_decode(const uint8_t*, size_t, uint8_t*, size_t);

namespace {

std::vector<uint8_t> read_file(const char* path) {
    std::ifstream file(path, std::ios::binary);
    if (!file) throw std::runtime_error("open fixture");
    return {std::istreambuf_iterator<char>(file), std::istreambuf_iterator<char>()};
}

class GuardedEnd {
public:
    explicit GuardedEnd(size_t size) {
        const size_t page = sysconf(_SC_PAGESIZE);
        const size_t accessible = ((size + page - 1) / page) * page;
        length_ = accessible + 2 * page;
        void* region = mmap(nullptr, length_, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (region == MAP_FAILED) throw std::runtime_error("mmap fixture");
        region_ = static_cast<uint8_t*>(region);
        if (mprotect(region_ + page, accessible, PROT_READ | PROT_WRITE) != 0) {
            munmap(region_, length_);
            throw std::runtime_error("mprotect fixture");
        }
        write_begin_ = region_ + page;
        buffer_ = write_begin_ + accessible - size;
    }

    GuardedEnd(const GuardedEnd&) = delete;
    GuardedEnd& operator=(const GuardedEnd&) = delete;
    ~GuardedEnd() { munmap(region_, length_); }

    uint8_t* data() const { return buffer_; }

    void fill_prefix() { std::fill(write_begin_, buffer_, mark); }
    bool prefix_intact() const { return std::all_of(write_begin_, buffer_, [](uint8_t b) { return b == mark; }); }

private:
    static constexpr uint8_t mark = 0x5d;
    uint8_t* region_;
    uint8_t* write_begin_;
    uint8_t* buffer_;
    size_t length_;
};

} // namespace

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    const auto archive = read_file(argv[1]);
    const auto expected = read_file(argv[2]);
    GuardedEnd input(archive.size()), output(expected.size());
    std::copy(archive.begin(), archive.end(), input.data());
    for (auto decode : {group2_decode, group4_decode}) {
        output.fill_prefix();
        std::transform(expected.begin(), expected.end(), output.data(), [](uint8_t byte) { return uint8_t(~byte); });
        if (!decode(input.data(), archive.size(), output.data(), expected.size()) || !output.prefix_intact() ||
            !std::equal(expected.begin(), expected.end(), output.data())) return 1;
    }
    return 0;
}
