#!/usr/bin/env python3
"""Polish Synth2+'s Windows global preset-search controls.

Fixes:
- Escape closes the preset browser immediately; it never clears the query.
- The edit field uses the current Synth2 browser palette instead of the system
  white EDIT background.
- The clear button is owner-drawn to match the active browser palette.
- WS_CLIPCHILDREN prevents parent GDI painting from flashing over child HWNDs
  while the browser is scrolled/repainted.

Run from the repository root. Only WindowsEditor.cpp/.hpp are modified.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
HEADER = ROOT / "Windows_Build" / "Source" / "WindowsEditor.hpp"
SOURCE = ROOT / "Windows_Build" / "Source" / "WindowsEditor.cpp"
SEARCH_MARKER = "// Synth2PresetSearchPatch: global preset-name search"
REFINEMENT_MARKER = "// Synth2PresetSearchPatch: readable results, clear button, persistent query"
POLISH_MARKER = "// Synth2PresetSearchPatch: escape closes browser; themed non-flickering controls"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one anchor for {label}; found {count}.")
    return text.replace(old, new, 1)


def patch_header(text: str) -> str:
    if POLISH_MARKER in text:
        return text
    if SEARCH_MARKER not in text or REFINEMENT_MARKER not in text:
        raise RuntimeError("The working global-search and refinement code is not present in WindowsEditor.hpp.")

    text = replace_once(
        text,
        """    HWND btnClearSearch_ = nullptr; // clears the query and returns focus to editSearch_
""",
        """    HWND btnClearSearch_ = nullptr; // clears the query and returns focus to editSearch_
    HBRUSH searchEditBrush_ = nullptr; // theme-matched EDIT background, cached to avoid GDI leaks
    COLORREF searchEditBrushColor_ = 0xFFFFFFFFu;
""",
        "cached themed search-field brush members",
    )
    # Store the marker adjacent to the new fields; this also makes reruns safe.
    text = replace_once(
        text,
        "    COLORREF searchEditBrushColor_ = 0xFFFFFFFFu;\n",
        "    COLORREF searchEditBrushColor_ = 0xFFFFFFFFu;\n    " + POLISH_MARKER + "\n",
        "header polish marker",
    )
    return text


def patch_source(text: str) -> str:
    if POLISH_MARKER in text:
        return text
    if SEARCH_MARKER not in text or REFINEMENT_MARKER not in text:
        raise RuntimeError("The working global-search and refinement code is not present in WindowsEditor.cpp.")

    # Prevent the parent editor's GDI back-buffer blits from painting across
    # native child controls. This is the likely source of wheel-scroll flicker.
    text = replace_once(
        text,
        "window_=CreateWindowExW(0,windowClass().Name(),L\"\",WS_CHILD|WS_VISIBLE|WS_CLIPSIBLINGS,",
        "window_=CreateWindowExW(0,windowClass().Name(),L\"\",WS_CHILD|WS_VISIBLE|WS_CLIPSIBLINGS|WS_CLIPCHILDREN,",
        "parent editor WS_CLIPCHILDREN style",
    )

    # Drop the OS 3-D edge. A custom outline is painted in drawBrowser and the
    # edit's client area is filled through WM_CTLCOLOREDIT using browser colors.
    text = replace_once(
        text,
        'editSearch_=CreateWindowExW(WS_EX_CLIENTEDGE,L"EDIT",searchQuery_.c_str(),',
        'editSearch_=CreateWindowExW(0,L"EDIT",searchQuery_.c_str(),',
        "remove default white/bevelled edit edge",
    )

    # Use an owner-drawn X so the clear affordance uses the same palette.
    text = replace_once(
        text,
        "WS_CHILD|WS_TABSTOP|BS_PUSHBUTTON|BS_FLAT,",
        "WS_CHILD|WS_TABSTOP|BS_OWNERDRAW,",
        "owner-drawn clear button style",
    )

    # Escape has one job while the browser is open: close it. The saved query
    # remains in memory/on disk and is restored next time the browser opens.
    text = replace_once(
        text,
        """    if(key==VK_ESCAPE) {
        if(browser_ && !writing_ && searchActive()) {
            if(editSearch_) { SetWindowTextW(editSearch_,L\"\"); SetFocus(editSearch_); }
            else { searchQuery_.clear(); rebuildSearchResults(); repaint(); }
            return true;
        }
        if(press_.active) dragEnd(false);
""",
        """    if(key==VK_ESCAPE) {
        if(press_.active) dragEnd(false);
""",
        "Escape closes browser instead of clearing the search query",
    )

    # Paint a quiet, theme-aware border behind the child controls. The fill is
    # the browser's configured background, never the Windows white EDIT face.
    text = replace_once(
        text,
        """    fill(g,p[kHeader],x+1,y+1,w-2,27);
    text(g,writing_?L\"Write patch\":L\"Banks\",x+7,y+2,135,24,12,p[kHeaderText],true);
""",
        """    fill(g,p[kHeader],x+1,y+1,w-2,27);
    if(!writing_) {
        const Color searchSurface=rgb(int(voiceGrid_[winvoice::BrowserBackground]));
        fill(g,searchSurface,203.5f,37.5f,136.f,20.f);
        roundedOutline(g,blend(searchSurface,p[kHeader],.55f),203.5f,37.5f,136.f,20.f,3.f,.85f);
    }
    text(g,writing_?L\"Write patch\":L\"Banks\",x+7,y+2,135,24,12,p[kHeaderText],true);
""",
        "theme-matched search-field surround in browser header",
    )

    # Theme the native EDIT child. Cache its brush and rebuild it only when the
    # active browser palette changes. Owner-draw the clear glyph with the same
    # colors and a contrast-safe foreground.
    text = replace_once(
        text,
        """    switch(msg) {
    case WM_ERASEBKGND:return 1;
""",
        """    switch(msg) {
    case WM_CTLCOLOREDIT:
        if(reinterpret_cast<HWND>(lp)==editSearch_) {
            HDC dc=reinterpret_cast<HDC>(wp);
            const uint32_t bgValue=voiceGrid_[winvoice::BrowserBackground];
            const uint32_t fgValue=voiceGrid_[winvoice::PresetName];
            const COLORREF background=RGB((bgValue>>16)&255u,(bgValue>>8)&255u,bgValue&255u);
            const COLORREF foreground=RGB((fgValue>>16)&255u,(fgValue>>8)&255u,fgValue&255u);
            if(!searchEditBrush_ || searchEditBrushColor_!=background) {
                if(searchEditBrush_) DeleteObject(searchEditBrush_);
                searchEditBrush_=CreateSolidBrush(background);
                searchEditBrushColor_=background;
            }
            SetBkMode(dc,OPAQUE);
            SetBkColor(dc,background);
            SetTextColor(dc,foreground);
            return reinterpret_cast<LRESULT>(searchEditBrush_ ? searchEditBrush_ : GetSysColorBrush(COLOR_WINDOW));
        }
        return DefWindowProcW(window_,msg,wp,lp);
    case WM_DRAWITEM: {
        auto* item=reinterpret_cast<DRAWITEMSTRUCT*>(lp);
        if(item && item->hwndItem==btnClearSearch_) {
            const bool hot=(item->itemState&(ODS_HOTLIGHT|ODS_SELECTED))!=0;
            const uint32_t bgValue=hot?voiceGrid_[winvoice::BrowserSelection]:voiceGrid_[winvoice::BrowserBackground];
            const uint32_t fgValue=voiceGrid_[winvoice::PresetName];
            const COLORREF background=RGB((bgValue>>16)&255u,(bgValue>>8)&255u,bgValue&255u);
            const int luminance=int(299*((bgValue>>16)&255u)+587*((bgValue>>8)&255u)+114*(bgValue&255u))/1000;
            const COLORREF foreground=hot?(luminance<140?RGB(255,255,255):RGB(16,16,16)):
                RGB((fgValue>>16)&255u,(fgValue>>8)&255u,fgValue&255u);
            HBRUSH brush=CreateSolidBrush(background);
            if(brush) { FillRect(item->hDC,&item->rcItem,brush); DeleteObject(brush); }
            SetBkMode(item->hDC,TRANSPARENT);
            SetTextColor(item->hDC,foreground);
            RECT glyphRect=item->rcItem;
            DrawTextW(item->hDC,L\"\\u00D7\",1,&glyphRect,DT_CENTER|DT_VCENTER|DT_SINGLELINE);
            if(item->itemState&ODS_FOCUS) DrawFocusRect(item->hDC,&item->rcItem);
            return TRUE;
        }
        return DefWindowProcW(window_,msg,wp,lp);
    }
    case WM_ERASEBKGND:return 1;
""",
        "themed EDIT and owner-drawn clear-button messages",
    )

    # Release the cached GDI brush with the other editor-owned native controls.
    text = replace_once(
        text,
        """    if(editSearch_) {DestroyWindow(editSearch_);editSearch_=nullptr;}
    if(btnClearSearch_) {DestroyWindow(btnClearSearch_);btnClearSearch_=nullptr;}
    if(window_) {KillTimer(window_,1);DestroyWindow(window_);window_=nullptr;windowClass().Release();}
""",
        """    if(editSearch_) {DestroyWindow(editSearch_);editSearch_=nullptr;}
    if(btnClearSearch_) {DestroyWindow(btnClearSearch_);btnClearSearch_=nullptr;}
    if(searchEditBrush_) {DeleteObject(searchEditBrush_);searchEditBrush_=nullptr;}
    searchEditBrushColor_=0xFFFFFFFFu;
    if(window_) {KillTimer(window_,1);DestroyWindow(window_);window_=nullptr;windowClass().Release();}
""",
        "search brush cleanup on host detach",
    )

    # Repaint child controls only on actual palette changes so their current
    # theme is reflected immediately when a user changes browser colours.
    text = replace_once(
        text,
        """    voiceGrid_=palette;
    sharedThemes().remember(theme_,&voiceGrid_);
""",
        """    voiceGrid_=palette;
    if(editSearch_) InvalidateRect(editSearch_,nullptr,TRUE);
    if(btnClearSearch_) InvalidateRect(btnClearSearch_,nullptr,FALSE);
    sharedThemes().remember(theme_,&voiceGrid_);
""",
        "refresh themed child controls after browser-palette changes",
    )

    # A theme session restore writes the palette directly rather than through
    # setVoiceGrid; refresh the controls there too.
    text = replace_once(
        text,
        """    voiceGrid_=winvoice::Load(storage::Root(),theme_);
    captureThemeResetBaseline();
""",
        """    voiceGrid_=winvoice::Load(storage::Root(),theme_);
    if(editSearch_) InvalidateRect(editSearch_,nullptr,TRUE);
    if(btnClearSearch_) InvalidateRect(btnClearSearch_,nullptr,FALSE);
    captureThemeResetBaseline();
""",
        "refresh themed child controls after session theme restore",
    )

    # Marker placed after the source edits have all matched.
    text = replace_once(
        text,
        "// Synth2PresetSearchPatch: readable results, clear button, persistent query",
        REFINEMENT_MARKER + "\n" + POLISH_MARKER,
        "source polish marker",
    )
    return text


def main() -> int:
    if not HEADER.is_file() or not SOURCE.is_file():
        print("ERROR: run this script from the Synth2 repository root.", file=sys.stderr)
        return 2

    header = HEADER.read_text(encoding="utf-8")
    source = SOURCE.read_text(encoding="utf-8")
    try:
        patched_header = patch_header(header)
        patched_source = patch_source(source)
    except RuntimeError as error:
        print(f"PATCH ABORTED: {error}", file=sys.stderr)
        print("No files were written. Check that the working preset-search changes are committed.", file=sys.stderr)
        return 3

    HEADER.write_text(patched_header, encoding="utf-8", newline="\n")
    SOURCE.write_text(patched_source, encoding="utf-8", newline="\n")
    print("Preset-search keyboard, flicker, and theme polish applied to WindowsEditor.cpp/.hpp.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
