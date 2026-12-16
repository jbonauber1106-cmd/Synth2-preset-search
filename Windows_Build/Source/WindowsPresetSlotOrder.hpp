#pragma once

// Small Windows preset-browser helpers.
// Keeps natural, case-insensitive display sorting separate from the real
// preset slot numbers used by Synth2's preset-loading code.

#include <algorithm>
#include <cwctype>
#include <numeric>
#include <string>
#include <vector>

namespace oxo::winpreset {

inline wchar_t FoldCase(wchar_t ch) noexcept {
    return static_cast<wchar_t>(std::towlower(static_cast<wint_t>(ch)));
}

// Natural, case-insensitive ordering: "Preset 2" sorts before "Preset 10".
// Numerically equivalent runs ("2" and "02") sort with fewer leading zeroes
// first. If the folded strings are otherwise equal, neither is considered
// less, allowing stable_sort to preserve the original slot order.
inline bool NaturalLess(const std::wstring& left, const std::wstring& right) noexcept {
    std::size_t i = 0;
    std::size_t j = 0;

    while (i < left.size() && j < right.size()) {
        const wchar_t a = left[i];
        const wchar_t b = right[j];
        const bool aDigit = a >= L'0' && a <= L'9';
        const bool bDigit = b >= L'0' && b <= L'9';

        if (aDigit && bDigit) {
            std::size_t aEnd = i;
            std::size_t bEnd = j;
            while (aEnd < left.size() && left[aEnd] >= L'0' && left[aEnd] <= L'9') ++aEnd;
            while (bEnd < right.size() && right[bEnd] >= L'0' && right[bEnd] <= L'9') ++bEnd;

            std::size_t aSignificant = i;
            std::size_t bSignificant = j;
            while (aSignificant < aEnd && left[aSignificant] == L'0') ++aSignificant;
            while (bSignificant < bEnd && right[bSignificant] == L'0') ++bSignificant;

            const std::size_t aDigits = aEnd - aSignificant;
            const std::size_t bDigits = bEnd - bSignificant;
            if (aDigits != bDigits) return aDigits < bDigits;

            for (std::size_t k = 0; k < aDigits; ++k) {
                const wchar_t da = left[aSignificant + k];
                const wchar_t db = right[bSignificant + k];
                if (da != db) return da < db;
            }

            // Same numeric value: prefer the representation with fewer
            // leading zeroes, e.g. "2" before "02".
            const std::size_t aRun = aEnd - i;
            const std::size_t bRun = bEnd - j;
            if (aRun != bRun) return aRun < bRun;

            i = aEnd;
            j = bEnd;
            continue;
        }

        const wchar_t foldedA = FoldCase(a);
        const wchar_t foldedB = FoldCase(b);
        if (foldedA != foldedB) return foldedA < foldedB;
        ++i;
        ++j;
    }

    return i == left.size() && j != right.size();
}

// Returns display-position -> original slot-index. Empty names can be kept
// at the end of a name-sorted bank so unused slots do not clutter the results.
inline std::vector<int> SlotOrder(const std::vector<std::wstring>& names,
                                  bool emptyLast) {
    std::vector<int> order(names.size());
    std::iota(order.begin(), order.end(), 0);
    std::stable_sort(order.begin(), order.end(), [&](int lhs, int rhs) {
        const bool lhsEmpty = names[static_cast<std::size_t>(lhs)].empty();
        const bool rhsEmpty = names[static_cast<std::size_t>(rhs)].empty();
        if (emptyLast && lhsEmpty != rhsEmpty) return !lhsEmpty;
        return NaturalLess(names[static_cast<std::size_t>(lhs)],
                           names[static_cast<std::size_t>(rhs)]);
    });
    return order;
}

// Converts a display position to its underlying preset slot.
inline int SlotAt(const std::vector<int>& order, int displayIndex) noexcept {
    if (displayIndex < 0 || static_cast<std::size_t>(displayIndex) >= order.size())
        return displayIndex;
    return order[static_cast<std::size_t>(displayIndex)];
}

// Converts an underlying preset slot back to its display position.
inline int PositionOf(const std::vector<int>& order, int slot) noexcept {
    const auto found = std::find(order.begin(), order.end(), slot);
    if (found == order.end()) return slot;
    return static_cast<int>(found - order.begin());
}

} // namespace oxo::winpreset
