#ifndef TEXTPREP_HPP
#define TEXTPREP_HPP

#include <climits>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>

namespace textprep {
static_assert(CHAR_BIT == 8, "TextPrep expects 8-bit bytes");
constexpr std::size_t max_bytes = 1048576;

struct InvalidText : std::invalid_argument {
    std::size_t offset;
    explicit InvalidText(std::size_t pos)
        : std::invalid_argument("malformed UTF-8 or NUL"), offset(pos) {}
};

namespace detail {
constexpr bool space(std::uint32_t cp) {
    return (cp >= 9 && cp <= 13) || cp == 32 || cp == 0x85 || cp == 0xa0 ||
           cp == 0x1680 || (cp >= 0x2000 && cp <= 0x200a) || cp == 0x2028 ||
           cp == 0x2029 || cp == 0x202f || cp == 0x205f || cp == 0x3000;
}

// Validate lead ranges and restricted second bytes before accumulating a scalar.
inline std::uint32_t read(std::string_view s, std::size_t &pos) {
    const auto begin = pos;
    const auto lead = static_cast<unsigned char>(s[pos++]);
    if (lead > 0 && lead < 128) return lead;
    if (lead < 0xc2 || lead > 0xf4) throw InvalidText(begin);
    const unsigned tails = lead < 0xe0 ? 1u : lead < 0xf0 ? 2u : 3u;
    if (s.size() - pos < tails) throw InvalidText(begin);
    const auto second = static_cast<unsigned char>(s[pos]);
    if ((lead == 0xe0 && second < 0xa0) || (lead == 0xed && second > 0x9f) ||
        (lead == 0xf0 && second < 0x90) || (lead == 0xf4 && second > 0x8f))
        throw InvalidText(begin);
    std::uint32_t cp = lead & (0x3fu >> tails);
    for (unsigned i = 0; i < tails; ++i) {
        const auto b = static_cast<unsigned char>(s[pos++]);
        if ((b & 0xc0u) != 0x80u) throw InvalidText(begin);
        cp = (cp << 6) | (b & 63u);
    }
    return cp;
}
}  // namespace detail

inline std::string normalize(std::string_view data, bool lower = false, bool keep_bom = false) {
    if (data.size() > max_bytes) throw std::length_error("TextPrep record too long");
    std::string result;
    result.reserve(data.size());
    bool pending = false;
    for (std::size_t pos = 0; pos < data.size();) {
        const auto start = pos;
        const auto cp = detail::read(data, pos);
        if (detail::space(cp)) {
            pending = !result.empty();
            continue;
        }
        if (result.empty() && !keep_bom && cp == 0xfeff) continue;
        if (pending) result.push_back(' ');
        pending = false;
        if (lower && cp >= 65 && cp <= 90)
            result.push_back(static_cast<char>(cp + 32));
        else
            result.append(data.substr(start, pos - start));
    }
    return result;
}
}  // namespace textprep
#endif
