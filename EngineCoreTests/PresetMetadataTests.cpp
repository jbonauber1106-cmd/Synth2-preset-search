#include "EngineCore/PresetMetadata.hpp"
#include "TestFramework.hpp"

using namespace oxo::s2;

OXO_TEST(PresetMetadataIdentifiesEnvelopeFamilies) {
    Sy1Patch patch;
    patch.values[kAmpAttack] = 0;
    patch.values[kAmpDecay] = 18;
    patch.values[kAmpSustain] = 12;
    patch.values[kAmpRelease] = 24;
    OXO_EXPECT(PresetMetadata(patch).find("Percussive") != std::string::npos);

    patch.values[kAmpDecay] = 42;
    patch.values[kAmpSustain] = 58;
    OXO_EXPECT(PresetMetadata(patch).find("Pluck") != std::string::npos);

    patch.values[kAmpAttack] = 32;
    OXO_EXPECT(PresetMetadata(patch).find("Pad") != std::string::npos);
}

OXO_TEST(PresetMetadataIdentifiesPlayingCharacteristics) {
    Sy1Patch patch;
    patch.values[kOsc2KbdTrack] = 0;
    patch.values[kOscMix] = 127;
    patch.values[kSubGain] = 0;
    patch.values[kPlayMode] = 1;
    patch.values[kArpOn] = 1;
    patch.values[kUnisonOn] = 1;
    patch.values[kEffectOn] = 1;

    const std::string metadata = PresetMetadata(patch);
    OXO_EXPECT(metadata.find("Single pitch") != std::string::npos);
    OXO_EXPECT(metadata.find("Mono") != std::string::npos);
    OXO_EXPECT(metadata.find("Arp") != std::string::npos);
    OXO_EXPECT(metadata.find("Unison") != std::string::npos);
    OXO_EXPECT(metadata.find("Effects") != std::string::npos);

    patch.values[kSubGain] = 20;
    OXO_EXPECT(PresetMetadata(patch).find("Single pitch") == std::string::npos);
}

OXO_TEST(PresetMetadataClassifiesFilterToneConservatively) {
    Sy1Patch patch;
    patch.values[kFilterAmount] = 64;

    patch.values[kFilterFreq] = 20;
    OXO_EXPECT(PresetToneTag(patch) == "Warm");

    patch.values[kFilterFreq] = 64;
    OXO_EXPECT(PresetToneTag(patch) == "Neutral");

    patch.values[kFilterFreq] = 110;
    OXO_EXPECT(PresetToneTag(patch) == "Bright");

    // A notch removes a band rather than giving a broad warm / bright tilt.
    patch.values[kFilterType] = 5;
    OXO_EXPECT(PresetToneTag(patch).empty());
}

OXO_TEST(PresetMetadataUsesFilterModeAndEnvelopeSustain) {
    Sy1Patch patch;
    patch.values[kFilterType] = 2; // high-pass
    patch.values[kFilterFreq] = 20;
    patch.values[kFilterAmount] = 64;
    OXO_EXPECT(PresetToneTag(patch) == "Neutral");

    patch.values[kFilterFreq] = 100;
    OXO_EXPECT(PresetToneTag(patch) == "Bright");

    // The filter envelope's sustain point changes the long-term cutoff.
    patch.values[kFilterType] = 0; // low-pass
    patch.values[kFilterFreq] = 64;
    patch.values[kFilterAmount] = 127;
    patch.values[kFilterSustain] = 127;
    OXO_EXPECT(PresetToneTag(patch) == "Bright");

    patch.values[kFilterAmount] = 0;
    OXO_EXPECT(PresetToneTag(patch) == "Warm");
}

OXO_TEST(PresetMetadataAccountsForOutputEqAndAmbiguity) {
    Sy1Patch patch;
    patch.values[kFilterAmount] = 64;
    patch.values[kFilterFreq] = 64;

    patch.values[kEqTone] = 24; // strong output low-pass
    OXO_EXPECT(PresetToneTag(patch) == "Warm");

    patch.values[kEqTone] = 116; // strong output high-pass
    OXO_EXPECT(PresetToneTag(patch) == "Bright");

    // Opposing extreme filter / EQ settings are mixed, not "Neutral".
    patch.values[kFilterFreq] = 20;
    OXO_EXPECT(PresetToneTag(patch).empty());

    // Strong resonance can dominate the filter cutoff's broad tonal tilt.
    patch.values[kEqTone] = 64;
    patch.values[kFilterRes] = 115;
    OXO_EXPECT(PresetToneTag(patch).empty());
}

OXO_TEST(PresetMetadataTreatsSaturationAsUncertaintyNotBrightness) {
    Sy1Patch patch;
    patch.values[kFilterFreq] = 20;
    patch.values[kFilterAmount] = 64;
    OXO_EXPECT(PresetToneTag(patch) == "Warm");

    // Saturation follows the filter and adds harmonics, so a warm-only
    // inference is softened rather than promoted to a Bright label.
    patch.values[kFilterSat] = 120;
    OXO_EXPECT(PresetToneTag(patch) == "Neutral");
}
