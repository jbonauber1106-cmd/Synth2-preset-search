#include "TestFramework.hpp"

#include "../EditorCore/SynthEditorCore.hpp"
#include "../EditorCore/State.hpp"

using namespace oxo;
using namespace oxo::s2;

namespace {
class LockTestEditor final : public SynthEditorCore {
public:
    std::array<int32_t, kLockableParamCount> values{};

    int32_t NativeValue(int id) override {
        return id >= 0 && id < kLockableParamCount ? values[size_t(id)] : 0;
    }
    void BeginEdit(int) override {}
    void PerformEdit(int id, int32_t value) override {
        if (id >= 0 && id < kLockableParamCount) values[size_t(id)] = value;
    }
    void EndEdit(int) override {}
    int32_t MidiCC(int) override { return 0; }
    void SetMidiCC(int, int32_t) override {}
    int32_t LastCC() override { return 0; }
    uint64_t VoiceStates() override { return 0; }
    void AllNotesOff() override {}
};
} // namespace

OXO_TEST(PatchLoadSkipsLockedParametersButManualEditsStillWork) {
    LockTestEditor editor;
    editor.values[size_t(kFilterFreq)] = 88;

    Sy1Patch patch = InitPatch();
    patch.values[size_t(kFilterFreq)] = 12;
    patch.values[size_t(kAmpAttack)] = 37;

    OXO_EXPECT(editor.ToggleParameterLock(kFilterFreq));
    OXO_EXPECT(editor.IsParameterLocked(kFilterFreq));
    OXO_EXPECT(!editor.ToggleParameterLock(kVolumeParamId)); // volume is never part of presets
    OXO_EXPECT(!editor.IsParameterLocked(kVolumeParamId));
    editor.ApplyPatch(patch);

    OXO_EXPECT_EQ(editor.values[size_t(kFilterFreq)], 88);
    OXO_EXPECT_EQ(editor.values[size_t(kAmpAttack)], 37);

    // A lock is a preset-load filter, not a parameter write guard. Manual
    // control and REAPER automation continue through PerformEdit unchanged.
    editor.BeginEdit(kFilterFreq);
    editor.PerformEdit(kFilterFreq, 19);
    editor.EndEdit(kFilterFreq);
    OXO_EXPECT_EQ(editor.values[size_t(kFilterFreq)], 19);

    OXO_EXPECT(!editor.ToggleParameterLock(kFilterFreq));
    editor.ApplyPatch(patch);
    OXO_EXPECT_EQ(editor.values[size_t(kFilterFreq)], 12);
}


OXO_TEST(PluginStateRoundTripsLocksAndKeepsLegacyStateCompatible) {
    vst3::PluginState state;
    state.patch = InitPatch();
    state.patch.name = "Lock test";
    state.editorWidth = 812;
    state.parameterLocks[size_t(kFilterFreq)] = 1;
    state.parameterLocks[size_t(kAmpAttack)] = 1;

    const std::vector<uint8_t> encoded = vst3::EncodeState(state);
    OXO_EXPECT(encoded.size() > 8);
    OXO_EXPECT_EQ(encoded[4], uint8_t(6));

    vst3::PluginState decoded;
    OXO_EXPECT(vst3::DecodeState(encoded.data(), encoded.size(), decoded));
    OXO_EXPECT_EQ(decoded.editorWidth, uint32_t(812));
    OXO_EXPECT_EQ(decoded.parameterLocks[size_t(kFilterFreq)], uint8_t(1));
    OXO_EXPECT_EQ(decoded.parameterLocks[size_t(kAmpAttack)], uint8_t(1));
    OXO_EXPECT_EQ(decoded.parameterLocks[size_t(kOsc1Shape)], uint8_t(0));
    OXO_EXPECT_EQ(decoded.patch.name, std::string("Lock test"));

    // Version 5 remains readable and still carries the Windows editor width.
    vst3::PluginState v5;
    v5.patch = InitPatch();
    v5.editorWidth = 812;
    const std::vector<uint8_t> v5Encoded = vst3::EncodeState(v5);
    OXO_EXPECT_EQ(v5Encoded[4], uint8_t(5));
    vst3::PluginState v5Decoded;
    OXO_EXPECT(vst3::DecodeState(v5Encoded.data(), v5Encoded.size(), v5Decoded));
    OXO_EXPECT_EQ(v5Decoded.editorWidth, uint32_t(812));
    OXO_EXPECT_EQ(v5Decoded.parameterLocks[size_t(kFilterFreq)], uint8_t(0));

    // An old v4 state with no lock data restores with every lock cleared.
    vst3::PluginState legacy;
    legacy.patch = InitPatch();
    const std::vector<uint8_t> oldEncoded = vst3::EncodeState(legacy);
    OXO_EXPECT_EQ(oldEncoded[4], uint8_t(4));
    vst3::PluginState oldDecoded;
    OXO_EXPECT(vst3::DecodeState(oldEncoded.data(), oldEncoded.size(), oldDecoded));
    for (uint8_t locked : oldDecoded.parameterLocks) OXO_EXPECT_EQ(locked, uint8_t(0));
}
