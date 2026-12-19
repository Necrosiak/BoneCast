// Same frame as Steamcord's expanded view, and the look of the quick menu (Steamcord #146):
// one background, the navigation in the dark block of the quick menu tabs. Business components stay shared with QAM.
const LINE = "1px solid rgba(255,255,255,.09)";
const PanelIcon = () => <svg viewBox="0 0 24 24" width="1em" height="1em" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"
  style={{ flexShrink: 0 }}><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M14 4h7v16h-7z" fill="currentColor" /></svg>;
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Focusable, DialogButton, NavEntryPositionPreferences } from "@decky/ui";
import { focusHalo } from "./components/Styled";
const Button = DialogButton as any;
export type ExpandedSection = { id: string; label: string; icon?: ReactNode; color?: string };
// A marker beside the frame lets us remove only the surrounding Steam dialog
// chrome. Work in its owner document (the plugin window is not the modal window),
// and restore owned style changes when the view closes.
function DialogChrome() {
  const marker = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const changes: { element: HTMLElement; property: string; before: string; priority: string }[] = [];
    const paint = () => {
      const el = marker.current, win = el?.ownerDocument.defaultView;
      if (!el?.isConnected || !win) return;
      let parent = el.parentElement;
      for (let i = 0; parent && i < 12; i++, parent = parent.parentElement) {
        if (parent.getBoundingClientRect().width >= win.innerWidth * .98) break;
        for (const property of ["background", "box-shadow", "border"]) {
          if (changes.some(c => c.element === parent && c.property === property)) continue;
          changes.push({ element: parent, property, before: parent.style.getPropertyValue(property), priority: parent.style.getPropertyPriority(property) });
          parent.style.setProperty(property, property === "background" ? "transparent" : "none", "important");
        }
      }
    };
    paint();
    const timers = [300, 800].map(ms => setTimeout(paint, ms));
    return () => {
      timers.forEach(clearTimeout);
      for (const change of changes.reverse()) {
        const current = change.element.style.getPropertyValue(change.property);
        if (current !== (change.property === "background" ? "transparent" : "none")) continue;
        if (change.before) change.element.style.setProperty(change.property, change.before, change.priority);
        else change.element.style.removeProperty(change.property);
      }
    };
  }, []);
  return <div ref={marker} style={{ display: "none" }} />;
}
function Item({ section, active, badge, onClick }: { section: ExpandedSection; active: boolean; badge?: string; onClick: () => void }) {
  const [focused, setFocused] = useState(false);
  return <Button noFocusRing aria-current={active ? "page" : undefined} onClick={onClick} onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
    onGamepadFocus={() => setFocused(true)} onGamepadBlur={() => setFocused(false)}
    style={{ display: "flex", alignItems: "center", gap: 10, width: "100%", margin: "0 0 3px", padding: "10px 12px",
      minWidth: 0, minHeight: 38, borderRadius: 8, color: "#fff", textAlign: "left", fontSize: 14, fontWeight: active ? 700 : 500,
      background: active ? (section.color || "#5865f2") : focused ? "rgba(255,255,255,.13)" : "transparent",
      ...focusHalo("#fff", focused) }}>
    {section.icon}<span style={{ flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis" }}>{section.label}</span>{badge && <span style={{ fontSize: 11, opacity: .7 }}>{badge}</span>}
  </Button>;
}
export function ExpandedFrame({ brand, icon, sections, selected, onSelect, onClose, closeLabel, children }:
  { brand: string; icon: ReactNode; sections: ExpandedSection[]; selected: string; onSelect: (id: string) => void;
    onClose: () => void; closeLabel: string; children: ReactNode }) {
  const title = sections.find(s => s.id === selected)?.label || brand;
  return <><DialogChrome /><Focusable flow-children="row" navEntryPreferPosition={NavEntryPositionPreferences.MAINTAIN_X} className="necro-expanded" onScroll={(e: any) => { e.currentTarget.scrollTop = 0; }}
    style={{ display: "flex", width: "96vw", height: "min(80vh, calc(100vh - 160px))", marginLeft: "calc((100% - 96vw) / 2)",
      boxSizing: "border-box", overflow: "hidden", borderRadius: 12, color: "#f4f5f7", background: "#0e151d",
      boxShadow: "0 22px 60px #0008" }}>
    <style>{`.necro-expanded-side {width:256px;padding:14px;box-sizing:border-box;}
      .necro-expanded-body {padding:24px 28px 18px;}
      @media(max-width:900px),(max-height:640px){.necro-expanded-side{width:220px;padding:9px;}
      .necro-expanded-body{padding:12px 14px;}}
      .necro-expanded-side::-webkit-scrollbar{display:none;}`}</style>
    <Focusable flow-children="column" className="necro-expanded-side"
      style={{ flexShrink: 0, minHeight: 0, overflow: "hidden", display: "flex", flexDirection: "column", borderRight: LINE }}>
      <div style={{ display: "flex", alignItems: "center", gap: 9, fontSize: 18, fontWeight: 800, minHeight: 32, boxSizing: "content-box", padding: "7px 8px 17px", flexShrink: 0 }}>{icon}{brand}</div>
      <Focusable flow-children="column" className="necro-expanded-sections" style={{ flex: "0 1 auto", minHeight: 0, overflowY: "auto", overflowX: "hidden", padding: "5px 5px 2px",
          boxSizing: "border-box", borderRadius: 11, background: "rgba(0,0,0,.3)", border: LINE, scrollbarWidth: "none" } as any}>
        {sections.map(s => <Item key={s.id} section={s} active={s.id === selected} onClick={() => onSelect(s.id)} />)}
      </Focusable>
      <div style={{ flexShrink: 0, marginTop: "auto", paddingTop: 12 }}><Item section={{ id: "close", label: closeLabel, icon: <PanelIcon /> }} badge="B" active={false} onClick={onClose} /></div>
    </Focusable>
    <Focusable flow-children="column" className="necro-expanded-body" style={{ flex: 1, minWidth: 0, minHeight: 0, display: "flex", flexDirection: "column", overflow: "hidden", boxSizing: "border-box" }}>
      <div style={{ flexShrink: 0, fontSize: 23, fontWeight: 800, paddingBottom: 15, marginBottom: 14, borderBottom: LINE }}>{title}</div>
      <div key={selected} style={{ flex: 1, minHeight: 0, overflowY: "auto", overflowX: "hidden", padding: 4 }}>{children}</div>
    </Focusable>
  </Focusable></>;
}
