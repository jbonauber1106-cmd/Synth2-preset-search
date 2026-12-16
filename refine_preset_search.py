#!/usr/bin/env python3
"""Refine the existing Synth2+ Windows preset-search UI.

Changes:
- Show only preset names in global search results (no bank/folder label or slot prefix).
- Add a compact clear (x) button beside the search field and return focus to the field.
- Persist the most recent query in Synth2's existing user-data directory.

Run from the Synth2 repository root. This script only modifies WindowsEditor.cpp/.hpp.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
HEADER = ROOT / "Windows_Build" / "Source" / "WindowsEditor.hpp"
SOURCE = ROOT / "Windows_Build" / "Source" / "WindowsEditor.cpp"
SEARCH_MARKER = "// Synth2PresetSearchPatch: global preset-name search"
REFINEMENT_MARKER = "// Synth2PresetSearchPatch: readable results, clear button, persistent query"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one anchor for {label}; found {count}.")
    return text.replace(old, new, 1)


def patch_header(text: str) -> str:
    if REFINEMENT_MARKER in text:
        return text
    if SEARCH_MARKER not in text:
        raise RuntimeError("The global preset-search implementation is not present in WindowsEditor.hpp.")

    text = replace_once(
        text,
        """    HWND window_ = nullptr;
    HWND editName_ = nullptr;
    HWND editSearch_ = nullptr; // global preset search (browser only)
""",
        """    HWND window_ = nullptr;
    HWND editName_ = nullptr;
    HWND editSearch_ = nullptr; // global preset search (browser only)
    HWND btnClearSearch_ = nullptr; // clears the query and returns focus to editSearch_
""",
        "clear-search button HWND",
    )
    text = replace_once(
        text,
        """    std::wstring searchQuery_;
    std::vector<SearchResult> searchResults_;
""",
        """    std::wstring searchQuery_;
    std::vector<SearchResult> searchResults_;
    bool searchStateInitialized_ = false;
""",
        "search persistence initialization state",
    )
    return text


def patch_source(text: str) -> str:
    if REFINEMENT_MARKER in text:
        return text
    if SEARCH_MARKER not in text:
        raise RuntimeError("The global preset-search implementation is not present in WindowsEditor.cpp.")

    # Load/store UTF-8 text in Synth2's existing per-user storage root. This
    # survives destruction/recreation of the VST3 editor and DAW restarts.
    text = replace_once(
        text,
        """constexpr UINT kEditSetCueBanner=0x1501; // EM_SETCUEBANNER; no Common Controls link needed
""",
        """constexpr UINT kEditSetCueBanner=0x1501; // EM_SETCUEBANNER; no Common Controls link needed
constexpr int kClearSearchControlId=0x5353;

// Synth2PresetSearchPatch: readable results, clear button, persistent query
std::wstring loadRememberedPresetSearch() {
    const auto root=storage::Root();
    if(root.empty()) return {};
    std::ifstream stream(root/"preset_search.txt",std::ios::binary);
    if(!stream) return {};
    std::string utf8((std::istreambuf_iterator<char>(stream)),{});
    if(stream.bad()) return {};
    if(utf8.size()>1024) utf8.resize(1024);
    if(utf8.empty()) return {};
    const int length=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,utf8.data(),int(utf8.size()),nullptr,0);
    if(length<=0) return {};
    std::wstring query(size_t(length),L'\\0');
    if(MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,utf8.data(),int(utf8.size()),query.data(),length)<=0) return {};
    if(query.size()>256) query.resize(256);
    return query;
}

void saveRememberedPresetSearch(const std::wstring& query) {
    const auto root=storage::Root();
    if(root.empty()) return;
    std::error_code ec;
    std::filesystem::create_directories(root,ec);
    const int length=WideCharToMultiByte(CP_UTF8,0,query.data(),int(query.size()),nullptr,0,nullptr,nullptr);
    if(length==0 && !query.empty()) return;
    std::string utf8(size_t(length),'\\0');
    if(length>0 && WideCharToMultiByte(CP_UTF8,0,query.data(),int(query.size()),utf8.data(),length,nullptr,nullptr)<=0) return;
    std::ofstream stream(root/"preset_search.txt",std::ios::binary|std::ios::trunc);
    if(stream && !utf8.empty()) stream.write(utf8.data(),std::streamsize(utf8.size()));
}
""",
        "persistent query storage helpers",
    )

    # Destroy both child controls when the browser closes or the host detaches
    # the plugin view. The saved query itself is intentionally left untouched.
    text = replace_once(
        text,
        """    if(editName_) {DestroyWindow(editName_);editName_=nullptr;}
    if(editSearch_) {DestroyWindow(editSearch_);editSearch_=nullptr;}
    if(window_) {KillTimer(window_,1);DestroyWindow(window_);window_=nullptr;windowClass().Release();}
""",
        """    if(editName_) {DestroyWindow(editName_);editName_=nullptr;}
    if(editSearch_) {DestroyWindow(editSearch_);editSearch_=nullptr;}
    if(btnClearSearch_) {DestroyWindow(btnClearSearch_);btnClearSearch_=nullptr;}
    if(window_) {KillTimer(window_,1);DestroyWindow(window_);window_=nullptr;windowClass().Release();}
""",
        "clear-button cleanup on detach",
    )

    # Do not clear the query when leaving the browser. The results can be
    # rebuilt from the cache when the browser is opened again.
    text = replace_once(
        text,
        """void WindowsEditor::closeBrowser() {
    browser_=writing_=false;
    searchQuery_.clear();
    searchResults_.clear();
    hoverChanged(-1,0);
""",
        """void WindowsEditor::closeBrowser() {
    browser_=writing_=false;
    hoverChanged(-1,0);
""",
        "preserve search query on browser close",
    )

    # Replace the initial search control function with an edit + clear button.
    old_control = """void WindowsEditor::updateSearchControl() {
    if(!window_) return;
    if(!browser_ || writing_) {
        if(editSearch_) { DestroyWindow(editSearch_); editSearch_=nullptr; }
        return;
    }
    const float sx=float(std::max(1,rect.getWidth()))/kDesignWidth;
    const float sy=float(std::max(1,rect.getHeight()))/kDesignHeight;
    if(!editSearch_) {
        editSearch_=CreateWindowExW(WS_EX_CLIENTEDGE,L"EDIT",searchQuery_.c_str(),
            WS_CHILD|WS_VISIBLE|ES_AUTOHSCROLL|WS_TABSTOP,
            int(204*sx),int(38*sy),int(136*sx),int(19*sy),
            window_,reinterpret_cast<HMENU>(static_cast<INT_PTR>(kSearchControlId)),
            win::ModuleInstance(),nullptr);
        if(editSearch_) {
            SendMessageW(editSearch_,WM_SETFONT,WPARAM(GetStockObject(DEFAULT_GUI_FONT)),TRUE);
            SendMessageW(editSearch_,EM_SETLIMITTEXT,256,0);
            SendMessageW(editSearch_,kEditSetCueBanner,TRUE,
                         reinterpret_cast<LPARAM>(L"Search all presets..."));
            SetWindowLongPtrW(editSearch_,GWLP_USERDATA,GetWindowLongPtrW(editSearch_,GWLP_WNDPROC));
            SetWindowLongPtrW(editSearch_,GWLP_WNDPROC,LONG_PTR(&WindowsEditor::searchFieldProc));
        }
    } else {
        MoveWindow(editSearch_,int(204*sx),int(38*sy),int(136*sx),int(19*sy),TRUE);
    }
}
"""
    new_control = """void WindowsEditor::updateSearchControl() {
    if(!window_) return;
    if(!searchStateInitialized_) {
        searchQuery_=loadRememberedPresetSearch();
        searchStateInitialized_=true;
        rebuildSearchResults();
    }
    if(!browser_ || writing_) {
        if(editSearch_) { DestroyWindow(editSearch_); editSearch_=nullptr; }
        if(btnClearSearch_) { DestroyWindow(btnClearSearch_); btnClearSearch_=nullptr; }
        return;
    }
    const float sx=float(std::max(1,rect.getWidth()))/kDesignWidth;
    const float sy=float(std::max(1,rect.getHeight()))/kDesignHeight;
    constexpr int editX=204, controlY=38, editWidth=116, buttonX=321, buttonWidth=19, controlHeight=19;
    if(!editSearch_) {
        editSearch_=CreateWindowExW(WS_EX_CLIENTEDGE,L"EDIT",searchQuery_.c_str(),
            WS_CHILD|WS_VISIBLE|ES_AUTOHSCROLL|WS_TABSTOP,
            int(editX*sx),int(controlY*sy),int(editWidth*sx),int(controlHeight*sy),
            window_,reinterpret_cast<HMENU>(static_cast<INT_PTR>(kSearchControlId)),
            win::ModuleInstance(),nullptr);
        if(editSearch_) {
            SendMessageW(editSearch_,WM_SETFONT,WPARAM(GetStockObject(DEFAULT_GUI_FONT)),TRUE);
            SendMessageW(editSearch_,EM_SETLIMITTEXT,256,0);
            SendMessageW(editSearch_,kEditSetCueBanner,TRUE,
                         reinterpret_cast<LPARAM>(L"Search all presets..."));
            SetWindowLongPtrW(editSearch_,GWLP_USERDATA,GetWindowLongPtrW(editSearch_,GWLP_WNDPROC));
            SetWindowLongPtrW(editSearch_,GWLP_WNDPROC,LONG_PTR(&WindowsEditor::searchFieldProc));
        }
    } else {
        MoveWindow(editSearch_,int(editX*sx),int(controlY*sy),int(editWidth*sx),int(controlHeight*sy),TRUE);
    }
    if(!btnClearSearch_) {
        btnClearSearch_=CreateWindowExW(0,L"BUTTON",L"\\x00D7",
            WS_CHILD|WS_TABSTOP|BS_PUSHBUTTON|BS_FLAT,
            int(buttonX*sx),int(controlY*sy),int(buttonWidth*sx),int(controlHeight*sy),
            window_,reinterpret_cast<HMENU>(static_cast<INT_PTR>(kClearSearchControlId)),
            win::ModuleInstance(),nullptr);
        if(btnClearSearch_) SendMessageW(btnClearSearch_,WM_SETFONT,WPARAM(GetStockObject(DEFAULT_GUI_FONT)),TRUE);
    } else {
        MoveWindow(btnClearSearch_,int(buttonX*sx),int(controlY*sy),int(buttonWidth*sx),int(controlHeight*sy),TRUE);
    }
    if(btnClearSearch_) ShowWindow(btnClearSearch_,searchQuery_.empty()?SW_HIDE:SW_SHOWNA);
}
"""
    text = replace_once(text, old_control, new_control, "search input and clear button layout")

    # Result cells now show only the preset name, using the full cell height.
    old_draw = """                const bool selected=hit.bank==selectedBank_ && hit.slot==selectedSlot_;
                const bool favourited=isFavourite(hit.bank,hit.slot);
                fill(g,selected?selectionFill:browserBackground,x0,y0,136.f,18.f);
                const Color bankInk=selected?selectionInk:rgb(0xAAB9C4);
                const Color nameInk=selected?selectionInk:
                    !presetTextColours_ && favourited ? rgb(0x56E496) : presetNameInk(hit.bank,hit.slot);
                text(g,bank.wideName,x0+3,y0,130.f,8.f,7.4f,bankInk,false,false,true);
                wchar_t prefix[16];
                std::swprintf(prefix,16,L"%03d: ",hit.slot+1);
                text(g,std::wstring(prefix)+toWide(name.c_str()),x0+3,y0+8,130.f,10.f,9.1f,
                     nameInk,false,false,true);
"""
    new_draw = """                const bool selected=hit.bank==selectedBank_ && hit.slot==selectedSlot_;
                const bool favourited=isFavourite(hit.bank,hit.slot);
                fill(g,selected?selectionFill:browserBackground,x0,y0,136.f,18.f);
                const Color nameInk=selected?selectionInk:
                    !presetTextColours_ && favourited ? rgb(0x56E496) : presetNameInk(hit.bank,hit.slot);
                // Keep search results clean: show only the preset name, not its bank,
                // folder path, or internal slot number.
                text(g,toWide(name.c_str()),x0+4,y0+2,128.f,14.f,10.0f,
                     nameInk,false,false,true);
"""
    text = replace_once(text, old_draw, new_draw, "preset-name-only search result rendering")

    # A clear-button click empties the persisted query; EN_CHANGE updates both
    # the in-memory result list and the text file, then focus returns to the edit.
    old_command = """    case WM_COMMAND:
        if(LOWORD(wp)==kSearchControlId && HIWORD(wp)==EN_CHANGE &&
           reinterpret_cast<HWND>(lp)==editSearch_) {
            const int length=GetWindowTextLengthW(editSearch_);
            std::wstring query(size_t(std::max(0,length))+1,L'\\0');
            GetWindowTextW(editSearch_,query.data(),length+1);
            query.resize(size_t(std::max(0,length)));
            if(query!=searchQuery_) {
                searchQuery_=std::move(query);
                slotScroll_=0;
                rebuildSearchResults();
                repaint();
            }
            return 0;
        }
        return DefWindowProcW(window_,msg,wp,lp);
"""
    new_command = """    case WM_COMMAND:
        if(LOWORD(wp)==kClearSearchControlId && HIWORD(wp)==BN_CLICKED &&
           reinterpret_cast<HWND>(lp)==btnClearSearch_) {
            if(editSearch_) {
                SetWindowTextW(editSearch_,L"");
                SetFocus(editSearch_);
                SendMessageW(editSearch_,EM_SETSEL,0,0);
            }
            return 0;
        }
        if(LOWORD(wp)==kSearchControlId && HIWORD(wp)==EN_CHANGE &&
           reinterpret_cast<HWND>(lp)==editSearch_) {
            const int length=GetWindowTextLengthW(editSearch_);
            std::wstring query(size_t(std::max(0,length))+1,L'\\0');
            GetWindowTextW(editSearch_,query.data(),length+1);
            query.resize(size_t(std::max(0,length)));
            if(query!=searchQuery_) {
                searchQuery_=std::move(query);
                saveRememberedPresetSearch(searchQuery_);
                if(btnClearSearch_) ShowWindow(btnClearSearch_,searchQuery_.empty()?SW_HIDE:SW_SHOWNA);
                slotScroll_=0;
                rebuildSearchResults();
                repaint();
            }
            return 0;
        }
        return DefWindowProcW(window_,msg,wp,lp);
"""
    text = replace_once(text, old_command, new_command, "clear button and persistent EN_CHANGE handling")

    # Add a marker only after every expected source anchor has matched.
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
        print("No files were written. Check that the first preset-search build is committed.", file=sys.stderr)
        return 3

    if REFINEMENT_MARKER not in patched_header:
        patched_header = patched_header.replace(
            "    bool searchStateInitialized_ = false;",
            "    bool searchStateInitialized_ = false;\n    " + REFINEMENT_MARKER,
            1,
        )
    if REFINEMENT_MARKER not in patched_source:
        raise RuntimeError("Internal error: refinement marker was not added to source.")

    HEADER.write_text(patched_header, encoding="utf-8", newline="\n")
    SOURCE.write_text(patched_source, encoding="utf-8", newline="\n")
    print("Preset-search refinements applied to WindowsEditor.cpp and WindowsEditor.hpp.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
