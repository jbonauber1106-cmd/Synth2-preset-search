#include "TestFramework.hpp"

#include "../EditorCore/SynthEditorCore.hpp"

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
