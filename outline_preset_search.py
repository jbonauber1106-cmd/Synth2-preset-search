#!/usr/bin/env python3
"""Make Synth2+'s global preset-search field outline clearly visible.

Run from the Synth2 repository root. This intentionally changes only the
search-field border drawn in WindowsEditor.cpp; search behavior, keyboard
handling, persistence, and scrolling behavior are left untouched.
"""
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parent / "Windows_Build" / "Source" / "WindowsEditor.cpp"
MARKER = "// Synth2PresetSearchPatch: clearer visible search outline"
OLD = """        roundedOutline(g,blend(searchSurface,p[kHeader],.55f),203.5f,37.5f,136.f,20.f,3.f,.85f);"""
NEW = """        const Color searchBorder=blend(searchSurface,p[kHeaderText],.42f);
        // Keep the outline just outside the native child HWNDs. WS_CLIPCHILDREN
        // clips parent painting from the EDIT and clear-button client areas.
        roundedOutline(g,searchBorder,202.5f,36.5f,139.f,22.f,3.25f,1.2f);
        """ + MARKER


def main() -> int:
    if not SOURCE.is_file():
        print("ERROR: run this patcher from the Synth2 repository root.", file=sys.stderr)
        return 2

    source = SOURCE.read_text(encoding="utf-8")
    if MARKER in source:
        print("Search outline refinement is already present; nothing to do.")
        return 0

    count = source.count(OLD)
    if count != 1:
        print(
            "PATCH ABORTED: expected exactly one existing subtle search-outline line; "
            f"found {count}. No source files were changed.",
            file=sys.stderr,
        )
        return 3

    updated = source.replace(OLD, NEW, 1)
    SOURCE.write_text(updated, encoding="utf-8", newline="\n")
    print("Applied clearer Synth2+ preset-search outline in WindowsEditor.cpp.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
