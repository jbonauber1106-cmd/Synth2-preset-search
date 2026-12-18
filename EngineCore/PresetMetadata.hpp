#pragma once

// Lightweight, deterministic descriptions inferred from native Synth1 patch
// parameters. These are hints for browsing, not claims about musical intent:
// only emit a label when the parameter combination gives a useful signal.

#include "Sy1Codec.hpp"

#include <string>
#include <string_view>
#include <vector>

namespace oxo::s2 {

inline std::string PresetMetadata(const Sy1Patch &patch) {
    const auto &v = patch.values;
    const int attack = v[kAmpAttack];
    const int decay = v[kAmpDecay];
    const int sustain = v[kAmpSustain];
    const int release = v[kAmpRelease];

    std::vector<std::string_view> tags;
    tags.reserve(7);

    // Envelope family. Values are native Synth1 knob values (0..127).
    // Very short, low-sustain envelopes read as hits; a short attack with a
    // falling body is a pluck; slow attacks / long releases are pads.
    if (attack <= 5 && decay <= 25 && sustain <= 28 && release <= 36) {
        tags.emplace_back("Percussive");
    } else if (attack <= 5 && decay <= 52 && sustain >= 29 && sustain <= 82 && release <= 52) {
        tags.emplace_back("Pluck");
    } else if (attack >= 18 || (attack >= 10 && release >= 72)) {
        tags.emplace_back("Pad");
    } else if (sustain >= 94 && release >= 64) {
        tags.emplace_back("Sustained");
    }

    // A fixed OSC2 tone is only advertised when OSC2 is the entire pitched
    // signal: OSC mix is 100% OSC2, its keyboard tracking is off, and the
    // key-tracking OSC1-derived sub oscillator is disabled.
    if (v[kOsc2KbdTrack] == 0 && v[kOscMix] == 127 && v[kSubGain] == 0)
        tags.emplace_back("Single pitch");

    if (v[kPlayMode] == 1) tags.emplace_back("Mono");
    else if (v[kPlayMode] == 2) tags.emplace_back("Legato");
    if (v[kArpOn] != 0) tags.emplace_back("Arp");
    if (v[kUnisonOn] != 0) tags.emplace_back("Unison");
    if (v[kEffectOn] != 0 || v[kDelayOn] != 0 || v[kChorusOn] != 0)
        tags.emplace_back("Effects");

    // Synth1's filter frequency is the cutoff control. Across its low-pass,
    // high-pass and band-pass modes, the higher setting shifts the effective
    // pass region upward; use broad thirds of the native 0..127 knob range.
    // The fork's notch mode removes a band rather than tilting the spectrum,
    // so do not infer Warm / Bright from its centre frequency alone.
    if (v[kFilterType] == 5) tags.emplace_back("Neutral");
    else if (v[kFilterFreq] <= 42) tags.emplace_back("Warm");
    else if (v[kFilterFreq] >= 85) tags.emplace_back("Bright");
    else tags.emplace_back("Neutral");

    std::string result;
    for (const auto tag : tags) {
        if (!result.empty()) result += " · ";
        result += tag;
    }
    return result;
}

} // namespace oxo::s2
