#!/usr/bin/env python3
"""Apply the optional global preset-name search UI to Synth2+'s Windows editor.

This is intentionally a narrow, build-time source patch. It only edits the
Windows editor files; the DSP engine, shared Swift editor, and preset files are
left untouched. It refuses to guess if the upstream source anchors change.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
HEADER = ROOT / "Windows_Build" / "Source" / "WindowsEditor.hpp"
SOURCE = ROOT / "Windows_Build" / "Source" / "WindowsEditor.cpp"
MARKER = "// Synth2PresetSearchPatch: global preset-name search"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one anchor for {label}; found {count}.")
    return text.replace(old, new, 1)


def patch_header(text: str) -> str:
    if MARKER in text:
        return text

    text = replace_once(
        text,
        """    struct Bank {
        std::string name;
        std::string source;
        bool readOnly = false;
        std::vector<std::string> slots;
        std::vector<uint32_t> slotColors; // RGB or winpresetcolour sentinel
        std::vector<int> slotOrder; // display position -> real slot number (never renumbers patches)
        std::wstring wideName; // for the natural sort
    };
""",
        """    struct Bank {
        std::string name;
        std::string source;
        bool readOnly = false;
        std::vector<std::string> slots;
        std::vector<uint32_t> slotColors; // RGB or winpresetcolour sentinel
        std::vector<int> slotOrder; // display position -> real slot number (never renumbers patches)
        std::wstring wideName; // for the natural sort
    };
    // Synth2PresetSearchPatch: global preset-name search. The pair always
    // points back to the real library bank and slot; results never renumber.
    struct SearchResult { int bank = -1; int slot = -1; };
""",
        "SearchResult structure",
    )
    text = replace_once(
        text,
        """    static LRESULT CALLBACK nameFieldProc(HWND field, UINT message, WPARAM w, LPARAM l);
    static constexpr UINT kFieldKeyMessage = WM_APP + 2; // name field: Return / Esc (wParam)
""",
        """    static LRESULT CALLBACK nameFieldProc(HWND field, UINT message, WPARAM w, LPARAM l);
    static LRESULT CALLBACK searchFieldProc(HWND field, UINT message, WPARAM w, LPARAM l);
    static constexpr UINT kFieldKeyMessage = WM_APP + 2; // edit field: Return / Esc (wParam)
    static constexpr int kSearchControlId = 0x5352;
    void updateSearchControl();
    void rebuildSearchResults();
    bool searchActive() const { return !searchQuery_.empty(); }
""",
        "search methods and control ID",
    )
    text = replace_once(
        text,
        """    HWND window_ = nullptr;
    HWND editName_ = nullptr;
""",
        """    HWND window_ = nullptr;
    HWND editName_ = nullptr;
    HWND editSearch_ = nullptr; // global preset search (browser only)
""",
        "search edit HWND",
    )
    text = replace_once(
        text,
        """    std::vector<Bank> banks_;
    std::vector<int> bankOrder_;
""",
        """    std::vector<Bank> banks_;
    std::vector<int> bankOrder_;
    std::wstring searchQuery_;
    std::vector<SearchResult> searchResults_;
""",
        "search query and result state",
    )
    return text


def patch_source(text: str) -> str:
    if MARKER in text:
        return text

    # Child HWNDs are destroyed with the editor window, but their cached
    # handles must be cleared before a host detaches and later reattaches it.
    text = replace_once(
        text,
        """    trackingMouseLeave_=false;
    if(editName_) {DestroyWindow(editName_);editName_=nullptr;}
    if(window_) {KillTimer(window_,1);DestroyWindow(window_);window_=nullptr;windowClass().Release();}
    releaseBuffers(); // the editor object may outlive its window: no bitmaps while closed
""",
        """    trackingMouseLeave_=false;
    if(editName_) {DestroyWindow(editName_);editName_=nullptr;}
    if(editSearch_) {DestroyWindow(editSearch_);editSearch_=nullptr;}
    if(window_) {KillTimer(window_,1);DestroyWindow(window_);window_=nullptr;windowClass().Release();}
    releaseBuffers(); // the editor object may outlive its window: no bitmaps while closed
""",
        "search control cleanup on detach",
    )

    # A fresh browser session starts with the unfiltered library view.
    text = replace_once(
        text,
        """void WindowsEditor::closeBrowser() {
    browser_=writing_=false;
    hoverChanged(-1,0);
""",
        """void WindowsEditor::closeBrowser() {
    browser_=writing_=false;
    searchQuery_.clear();
    searchResults_.clear();
    hoverChanged(-1,0);
""",
        "clear search on browser close",
    )

    # Keep the selected match visible in the filtered grid. The normal helper
    # uses source-bank slot positions, which are unrelated to global result rows.
    text = replace_once(
        text,
        """void WindowsEditor::loadSlot(int bank,int slot) {
    if(!hooks_.loadLibraryPatch || !hooks_.loadLibraryPatch(hooks_.ctx,bank,slot)) return;
    if(bank!=selectedBank_) slotScroll_=0;
    selectedBank_=bank;selectedSlot_=slot;
    scrollBankIntoView(bank);
    scrollSlotIntoView(bank,slot);
    repaint();
}
""",
        """void WindowsEditor::loadSlot(int bank,int slot) {
    if(!hooks_.loadLibraryPatch || !hooks_.loadLibraryPatch(hooks_.ctx,bank,slot)) return;
    if(bank!=selectedBank_) slotScroll_=0;
    selectedBank_=bank;selectedSlot_=slot;
    scrollBankIntoView(bank);
    if(searchActive()) {
        const auto match=std::find_if(searchResults_.begin(),searchResults_.end(),[&](const SearchResult& item) {
            return item.bank==bank && item.slot==slot;
        });
        if(match!=searchResults_.end()) {
            const int count=int(searchResults_.size());
            const int rows=std::max(1,(count+3)/4);
            const int row=int(match-searchResults_.begin())%rows;
            if(row<slotScroll_) slotScroll_=row;
            else if(row>=slotScroll_+20) slotScroll_=row-19;
        }
    } else scrollSlotIntoView(bank,slot);
    repaint();
}
""",
        "keep selected search result visible",
    )

    # Small constants used by the standard Win32 EDIT control.
    text = replace_once(
        text,
        """constexpr int kThemeCommand=1000; // theme menu items: kThemeCommand + index into the picks
""",
        """constexpr int kThemeCommand=1000; // theme menu items: kThemeCommand + index into the picks
constexpr UINT kEditSetCueBanner=0x1501; // EM_SETCUEBANNER; no Common Controls link needed
""",
        "edit cue-banner message",
    )

    # Search box follows the same native child-control lifecycle as the Write
    # dialog's name field, and is recreated/resized when the browser changes.
    text = replace_once(
        text,
        """void WindowsEditor::updateEditControl() {
    if(!window_) return;
""",
        """void WindowsEditor::updateEditControl() {
    if(!window_) return;
    updateSearchControl();
""",
        "search control lifecycle hook",
    )

    text = replace_once(
        text,
        """void WindowsEditor::drawBrowser(Graphics& g) {
""",
        """// Synth2PresetSearchPatch: global preset-name search
void WindowsEditor::updateSearchControl() {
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
            int(145*sx),int(38*sy),int(194*sx),int(19*sy),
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
        MoveWindow(editSearch_,int(145*sx),int(38*sy),int(194*sx),int(19*sy),TRUE);
    }
}

void WindowsEditor::rebuildSearchResults() {
    searchResults_.clear();
    if(searchQuery_.empty()) return;

    std::wstring needle=searchQuery_;
    const auto fold=[](std::wstring& value) {
        std::transform(value.begin(),value.end(),value.begin(),
                       [](wchar_t ch){ return static_cast<wchar_t>(std::towlower(ch)); });
    };
    // Ignore accidental leading/trailing spaces, but preserve spaces inside a name.
    while(!needle.empty() && std::iswspace(needle.front())) needle.erase(needle.begin());
    while(!needle.empty() && std::iswspace(needle.back())) needle.pop_back();
    if(needle.empty()) return;
    fold(needle);

    // Match the browser's current bank order and per-bank sort order, while
    // retaining the original numeric slot in each result.
    for(const int bankIndex:bankOrder_) {
        if(bankIndex<0 || bankIndex>=int(banks_.size())) continue;
        const auto& bank=banks_[size_t(bankIndex)];
        for(int displayIndex=0;displayIndex<int(bank.slots.size());++displayIndex) {
            const int slot=displaySlotAt(bankIndex,displayIndex);
            if(slot<0 || slot>=int(bank.slots.size()) || bank.slots[size_t(slot)].empty()) continue;
            std::wstring name=toWide(bank.slots[size_t(slot)].c_str());
            fold(name);
            if(name.find(needle)!=std::wstring::npos)
                searchResults_.push_back({bankIndex,slot});
        }
    }
}

void WindowsEditor::drawBrowser(Graphics& g) {
""",
        "search control and result builder",
    )

    # Refresh results after the library has been replaced/rescanned.
    text = replace_once(
        text,
        """    bankScroll_=std::clamp(bankScroll_,0,std::max(0,bankRowCount()-20));
    repaint();
}
int WindowsEditor::userBank() const {
""",
        """    bankScroll_=std::clamp(bankScroll_,0,std::max(0,bankRowCount()-20));
    rebuildSearchResults();
    if(searchActive()) {
        const int rows=std::max(1,(int(searchResults_.size())+3)/4);
        slotScroll_=std::clamp(slotScroll_,0,std::max(0,rows-20));
    }
    repaint();
}
int WindowsEditor::userBank() const {
""",
        "rebuild after library refresh",
    )

    # Treat search results as a separate display list while retaining the
    # existing four-column, column-major browser geometry.
    text = replace_once(
        text,
        """    int count=-1;
    if(writing_ && selectedBank_==kNewUserBank) count=s2::kBankSlots;
    else if(!writing_ && selectedBank_==kFavouritesBank) count=int(favourites_.size());
    else if(selectedBank_>=0 && selectedBank_<int(banks_.size())) count=int(banks_[size_t(selectedBank_)].slots.size());
    if(count<=0) return -1;
    const bool favouriteView=!writing_ && selectedBank_==kFavouritesBank;
""",
        """    int count=-1;
    const bool searchView=!writing_ && searchActive();
    if(searchView) count=int(searchResults_.size());
    else if(writing_ && selectedBank_==kNewUserBank) count=s2::kBankSlots;
    else if(!writing_ && selectedBank_==kFavouritesBank) count=int(favourites_.size());
    else if(selectedBank_>=0 && selectedBank_<int(banks_.size())) count=int(banks_[size_t(selectedBank_)].slots.size());
    if(count<=0) return -1;
    const bool favouriteView=!writing_ && selectedBank_==kFavouritesBank;
""",
        "slot hit-test search count",
    )
    text = replace_once(
        text,
        """    // A sorted display never changes the actual slot number used by hooks,
    // Favourites, deleting, dragging, writing, or host preset state.
    return !writing_ && selectedBank_>=0 ? displaySlotAt(selectedBank_,index) : index;
""",
        """    // Search result indices are display-only; browserClick resolves them
    // through searchResults_ before loading the original bank/slot.
    if(searchView) return index;
    // A sorted display never changes the actual slot number used by hooks,
    // Favourites, deleting, dragging, writing, or host preset state.
    return !writing_ && selectedBank_>=0 ? displaySlotAt(selectedBank_,index) : index;
""",
        "slot hit-test result mapping",
    )

    # Display a two-line result cell: preset name, then its source bank.
    text = replace_once(
        text,
        """    if(knownRevision_<=0) {
        text(g,L\"Scanning preset banks in the background...\",204,90,510,30,12,rgb(0xC1DCE0));
        return;
    }
    if(selectedBank_==-1) {
""",
        """    if(knownRevision_<=0) {
        text(g,L\"Scanning preset banks in the background...\",204,90,510,30,12,rgb(0xC1DCE0));
        return;
    }
    if(!writing_ && searchActive()) {
        const int count=int(searchResults_.size());
        if(count==0) {
            text(g,L\"No presets match that name.\",220,88,490,25,12,rgb(0xC1DCE0));
            text(g,L\"Try a shorter or different search.\",220,112,490,20,10,p[kDisplayText]);
            return;
        }
        const int rows=std::max(1,(count+3)/4);
        for(int rr=0;rr<20;rr++) {
            const int row=rr+slotScroll_;
            if(row>=rows) break;
            for(int col=0;col<4;col++) {
                const int index=col*rows+row;
                if(index>=count) continue;
                const auto& hit=searchResults_[size_t(index)];
                if(hit.bank<0 || hit.bank>=int(banks_.size())) continue;
                const auto& bank=banks_[size_t(hit.bank)];
                if(hit.slot<0 || hit.slot>=int(bank.slots.size())) continue;
                const std::string& name=bank.slots[size_t(hit.slot)];
                if(name.empty()) continue;
                const float x0=204.f+float(col)*138.5f;
                const float y0=65.f+float(rr)*20.f;
                const bool selected=hit.bank==selectedBank_ && hit.slot==selectedSlot_;
                const bool favourited=isFavourite(hit.bank,hit.slot);
                fill(g,selected?selectionFill:browserBackground,x0,y0,136.f,18.f);
                const Color bankInk=selected?selectionInk:rgb(0xAAB9C4);
                const Color nameInk=selected?selectionInk:
                    !presetTextColours_ && favourited ? rgb(0x56E496) : presetNameInk(hit.bank,hit.slot);
                text(g,bank.wideName,x0+3,y0,130.f,8.f,7.4f,bankInk,false,false,true);
                wchar_t prefix[16];
                std::swprintf(prefix,16,L\"%03d: \",hit.slot+1);
                text(g,std::wstring(prefix)+toWide(name.c_str()),x0+3,y0+8,130.f,10.f,9.1f,
                     nameInk,false,false,true);
            }
        }
        return;
    }
    if(selectedBank_==-1) {
""",
        "draw search results view",
    )

    # Wheel scroll uses the filtered result count when the search is active.
    text = replace_once(
        text,
        """        } else if(selectedBank_==kFavouritesBank || selectedBank_==kNewUserBank ||
                  (selectedBank_>=0 && selectedBank_<int(banks_.size()))) {
            const int count=selectedBank_==kFavouritesBank?int(favourites_.size()):
                selectedBank_==kNewUserBank?s2::kBankSlots:int(banks_[size_t(selectedBank_)].slots.size());
""",
        """        } else if(searchActive() || selectedBank_==kFavouritesBank || selectedBank_==kNewUserBank ||
                  (selectedBank_>=0 && selectedBank_<int(banks_.size()))) {
            const int count=searchActive()?int(searchResults_.size()):
                selectedBank_==kFavouritesBank?int(favourites_.size()):
                selectedBank_==kNewUserBank?s2::kBankSlots:int(banks_[size_t(selectedBank_)].slots.size());
""",
        "search result wheel scrolling",
    )

    # Search results are not bank-specific context-menu targets. Avoid mapping
    # a filtered index onto whichever bank happened to be selected beforehand.
    text = replace_once(
        text,
        """bool WindowsEditor::showLibraryMenu(float x,float y,int screenX,int screenY) {
    if(!browser_ || !kBrowserRect.Contains(x,y)) return false;
""",
        """bool WindowsEditor::showLibraryMenu(float x,float y,int screenX,int screenY) {
    if(!browser_ || !kBrowserRect.Contains(x,y)) return false;
    if(!writing_ && searchActive() && x>=204.f) return true;
""",
        "disable ambiguous context menu over global results",
    )

    # Search result clicks always load the result's actual source bank/slot.
    # They deliberately do not start the existing in-bank drag operation.
    text = replace_once(
        text,
        """        if(const int index=slotAt(x,y); index>=0) {
            // A patch may be dragged: its click acts on release (as a tap),
            // unless it turned into a drag. Empty slots act at once.
            const bool patch=selectedBank_>=0 && !banks_[size_t(selectedBank_)].slots[size_t(index)].empty();
""",
        """        if(const int index=slotAt(x,y); index>=0) {
            if(!writing_ && searchActive()) {
                if(index<int(searchResults_.size())) {
                    const auto hit=searchResults_[size_t(index)];
                    loadSlot(hit.bank,hit.slot);
                    if(doubleClick) closeBrowser();
                }
                return;
            }
            // A patch may be dragged: its click acts on release (as a tap),
            // unless it turned into a drag. Empty slots act at once.
            const bool patch=selectedBank_>=0 && !banks_[size_t(selectedBank_)].slots[size_t(index)].empty();
""",
        "search click result resolution",
    )

    # Native search edit sends EN_CHANGE. Read the text and rebuild the list
    # only on actual edits, not while painting or loading a patch.
    text = replace_once(
        text,
        """    case WM_TIMER:if(wp==1)tick();return 0;
    case kUpdateMessage:updateArrived();return 0;
""",
        """    case WM_TIMER:if(wp==1)tick();return 0;
    case kUpdateMessage:updateArrived();return 0;
    case WM_COMMAND:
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
""",
        "search field EN_CHANGE handler",
    )

    # Escape clears an active search before it closes the browser. Enter loads
    # the selected match (or first result); arrows navigate results when the
    # editor, rather than the text field, has focus.
    text = replace_once(
        text,
        """    if(key==VK_ESCAPE) {
        if(press_.active) dragEnd(false);
        else if(browser_) closeBrowser();
""",
        """    if(key==VK_ESCAPE) {
        if(browser_ && !writing_ && searchActive()) {
            if(editSearch_) { SetWindowTextW(editSearch_,L\"\"); SetFocus(editSearch_); }
            else { searchQuery_.clear(); rebuildSearchResults(); repaint(); }
            return true;
        }
        if(press_.active) dragEnd(false);
        else if(browser_) closeBrowser();
""",
        "escape clears search",
    )
    text = replace_once(
        text,
        """    if(key==VK_RETURN) {
        if(writing_) commitWrite(); else closeBrowser();
        return true;
    }
    if(writing_ || (key!=VK_UP && key!=VK_DOWN && key!=VK_LEFT && key!=VK_RIGHT)) return false;
""",
        """    if(key==VK_RETURN) {
        if(browser_ && !writing_ && searchActive()) {
            if(!searchResults_.empty()) {
                auto match=std::find_if(searchResults_.begin(),searchResults_.end(),[this](const SearchResult& item) {
                    return item.bank==selectedBank_ && item.slot==selectedSlot_;
                });
                if(match==searchResults_.end()) match=searchResults_.begin();
                loadSlot(match->bank,match->slot);
            }
            return true;
        }
        if(writing_) commitWrite(); else closeBrowser();
        return true;
    }
    if(writing_ || (key!=VK_UP && key!=VK_DOWN && key!=VK_LEFT && key!=VK_RIGHT)) return false;
    if(searchActive()) {
        if(searchResults_.empty()) return true;
        auto match=std::find_if(searchResults_.begin(),searchResults_.end(),[this](const SearchResult& item) {
            return item.bank==selectedBank_ && item.slot==selectedSlot_;
        });
        int index=match==searchResults_.end() ?
            ((key==VK_UP || key==VK_LEFT) ? int(searchResults_.size()) : -1) :
            int(match-searchResults_.begin());
        index=std::clamp(index+((key==VK_UP || key==VK_LEFT)?-1:1),0,int(searchResults_.size())-1);
        loadSlot(searchResults_[size_t(index)].bank,searchResults_[size_t(index)].slot);
        return true;
    }
""",
        "search keyboard navigation",
    )

    # The new field consumes Enter/Escape, forwarding them to the same editor
    # key handler as the existing Write-name field.
    text = replace_once(
        text,
        """LRESULT CALLBACK WindowsEditor::nameFieldProc(HWND field,UINT msg,WPARAM wp,LPARAM lp) {
    const auto previous=reinterpret_cast<WNDPROC>(GetWindowLongPtrW(field,GWLP_USERDATA));
    if(msg==WM_KEYDOWN && (wp==VK_RETURN || wp==VK_ESCAPE)) {
        PostMessageW(GetParent(field),kFieldKeyMessage,wp,0);
        return 0;
    }
    if(msg==WM_CHAR && (wp==L'\\r' || wp==0x1B)) return 0;
    return CallWindowProcW(previous,field,msg,wp,lp);
}
""",
        """LRESULT CALLBACK WindowsEditor::nameFieldProc(HWND field,UINT msg,WPARAM wp,LPARAM lp) {
    const auto previous=reinterpret_cast<WNDPROC>(GetWindowLongPtrW(field,GWLP_USERDATA));
    if(msg==WM_KEYDOWN && (wp==VK_RETURN || wp==VK_ESCAPE)) {
        PostMessageW(GetParent(field),kFieldKeyMessage,wp,0);
        return 0;
    }
    if(msg==WM_CHAR && (wp==L'\\r' || wp==0x1B)) return 0;
    return CallWindowProcW(previous,field,msg,wp,lp);
}
LRESULT CALLBACK WindowsEditor::searchFieldProc(HWND field,UINT msg,WPARAM wp,LPARAM lp) {
    const auto previous=reinterpret_cast<WNDPROC>(GetWindowLongPtrW(field,GWLP_USERDATA));
    if(msg==WM_KEYDOWN && (wp==VK_RETURN || wp==VK_ESCAPE)) {
        PostMessageW(GetParent(field),kFieldKeyMessage,wp,0);
        return 0;
    }
    if(msg==WM_CHAR && (wp==L'\\r' || wp==0x1B)) return 0;
    return CallWindowProcW(previous,field,msg,wp,lp);
}
""",
        "search field keyboard subclass",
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
        print("No files were written. The repository source may have changed.", file=sys.stderr)
        return 3

    # Add a marker to both files only after all anchors have matched.
    patched_header = patched_header.replace(
        "    // Synth2PresetSearchPatch: global preset-name search.",
        "    // Synth2PresetSearchPatch: global preset-name search.",
        1,
    )
    patched_source = patched_source.replace(
        "// Synth2PresetSearchPatch: global preset-name search",
        MARKER,
        1,
    )
    HEADER.write_text(patched_header, encoding="utf-8", newline="\n")
    SOURCE.write_text(patched_source, encoding="utf-8", newline="\n")
    print("Preset search patch applied to WindowsEditor.hpp and WindowsEditor.cpp.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
