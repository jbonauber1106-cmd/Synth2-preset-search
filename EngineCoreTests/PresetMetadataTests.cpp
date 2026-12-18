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


OXO_TEST(PresetMetadataClassifiesFilterTone) {
    Sy1Patch patch;
    patch.values[kFilterFreq] = 20;
    OXO_EXPECT(PresetMetadata(patch).find("Warm") != std::string::npos);

    patch.values[kFilterFreq] = 64;
    OXO_EXPECT(PresetMetadata(patch).find("Neutral") != std::string::npos);

    patch.values[kFilterFreq] = 110;
    OXO_EXPECT(PresetMetadata(patch).find("Bright") != std::string::npos);
}

    patch.values[kFilterType] = 5;
    patch.values[kFilterFreq] = 110;
    OXO_EXPECT(PresetMetadata(patch).find("Neutral") != std::string::npos);
