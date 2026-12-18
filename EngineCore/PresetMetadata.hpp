#pragma once

// Lightweight, deterministic descriptions inferred from native Synth1 patch
// parameters. These are hints for browsing, not claims about musical intent:
// only emit a label when the parameter combination gives a useful signal.

#include "Sy1Codec.hpp"

#include <algorithm>
#include <string>
#include <string_view>
#include <vector>

namespace oxo::s2 {

// Estimate the sustained tonal balance from the filter and output EQ controls.
// This is deliberately conservative: it is not a spectral analysis, and it
// does not try to summarize oscillator waveforms or every modulation source.
inline std::string_view PresetToneTag(const Sy1Patch &patch) {
    const auto &v = patch.values;
    int score = 0;
    int filterScore = 0;
    int eqToneScore = 0;
    bool filterEvidence = false;
    bool eqToneEvidence = false;

    const int filterType = v[kFilterType];

    // Types 0/1/4 are low-pass, 2 is high-pass, 3 is band-pass, and 5 is
    // notch. A notch removes a band rather than tilting the whole spectrum,
    // so it is not enough by itself to call a patch warm or bright.
    // Strong resonance can make the cutoff peak dominate; velocity-switched
    // filter envelopes also make one static cutoff estimate unreliable.
    if (filterType >= 0 && filterType <= 4 && v[kFilterRes] < 104 &&
        v[kFilterVelSwitch] == 0) {
        const double base = std::clamp(double(v[kFilterFreq]), 0.0, 127.0);
        const double envDepth = (v[kFilterAmount] - 64) * 1.984;
        const double low = base - 2.1;
        const double target = std::clamp(base + envDepth, -2.0, 125.0);
        const double sustain = std::clamp(v[kFilterSustain] / 127.0, 0.0, 1.0);

        // The envelope moves from base - 2.1 to its target. Use the sustain
        // point as the long-term estimate; attack/decay transients are not
        // represented by a single descriptive word.
        const double sustainedCutoff = low + (target - low) * sustain;

        if (filterType == 2) {
            // A low high-pass cutoff mostly trims sub-bass; only a high
            // cutoff gives a clear, broad shift toward a thinner/brighter tone.
            if (sustainedCutoff >= 85.0) filterScore = 2;
        } else {
            // Low-pass and band-pass centre/cutoff positions move the
            // emphasized region in the expected low-to-high direction.
            if (sustainedCutoff <= 42.0) filterScore = -2;
            else if (sustainedCutoff >= 85.0) filterScore = 2;
        }

        score += filterScore;
        filterEvidence = true;
    }

    // The always-on EQ tone stage is a low-pass up to 64 (64 = 22 kHz),
    // then a high-pass above 64. Only extreme settings are strong enough to
    // override the more local filter estimate.
    if (v[kEqTone] <= 32) {
        eqToneScore = -2;
        eqToneEvidence = true;
    } else if (v[kEqTone] >= 110) {
        eqToneScore = 2;
        eqToneEvidence = true;
    }
    score += eqToneScore;

    // A strong peak-EQ move can gently reinforce the estimate, but it is
    // intentionally weaker than the main filter / EQ-tone stages.
    const int eqDelta = v[kEqLevel] - 64;
    const int eqStrength = eqDelta < 0 ? -eqDelta : eqDelta;
    if (eqStrength >= 24) {
        if (v[kEqFreq] >= 90) score += eqDelta > 0 ? 1 : -1;
        else if (v[kEqFreq] <= 35) score += eqDelta > 0 ? -1 : 1;
    }

    // Filter saturation is applied after the filter and adds harmonics.
    // Soften a warm-only inference at high drive; do not call saturation
    // alone "bright".
    if (filterEvidence && v[kFilterSat] >= 96 && score < 0) ++score;

    // A strong low-pass filter and strong high-pass EQ (or vice versa) are
    // genuinely conflicting clues, not evidence for a neutral middle.
    if ((filterScore <= -2 && eqToneScore >= 2) ||
        (filterScore >= 2 && eqToneScore <= -2))
        return {};

    if (score <= -2) return "Warm";
    if (score >= 2) return "Bright";
    if (filterEvidence || eqToneEvidence) return "Neutral";
    return {};
}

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

    const std::string_view tone = PresetToneTag(patch);
    if (!tone.empty()) tags.emplace_back(tone);

    std::string result;
    for (const auto tag : tags) {
        if (!result.empty()) result += " · ";
        result += tag;
    }
    return result;
}

} // namespace oxo::s2
