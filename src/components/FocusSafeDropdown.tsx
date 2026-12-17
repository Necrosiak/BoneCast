// BoneCast #25 : menu déroulant standard de Decky, avec le focus manette
// rendu à son bouton quand le menu se ferme.
//
// Mesuré le 06/12 sur la BC-250 (appuis manette simulés) : à la fermeture du
// menu « Réduction du bruit » — choix, B ou « Annuler » — Steam reposait le
// focus sur l'interrupteur « Enregistrer le live localement » situé dessous ;
// l'appui suivant de la manette activait alors l'enregistrement. On rend donc
// le focus au bouton du menu, là où l'utilisateur l'attend.
import { forwardRef, useEffect, useRef, useState } from "react";
import { DialogButton, Dropdown } from "@decky/ui";
import type { DropdownItemProps } from "@decky/ui";

// Après la fermeture du menu, un focus() du DOM ne déplace plus le focus
// manette (vérifié sur la BC-250) : on passe par l'arbre de navigation de
// Steam (nœud du bouton → BTakeFocus). API interne de Steam : tout est sous
// try/catch, et focus() reste le repli.
export function takeNavFocus(btn: HTMLElement): boolean {
  try {
    const nav = (window as any).FocusNavController;
    const ctx = nav?.GetActiveContext?.() ?? nav?.FindAnActiveContext?.();
    const tree = ctx?.m_LastActiveNavTree;
    const seen = new Set<any>();
    const find = (n: any): any => {
      if (!n || seen.has(n)) return null;
      seen.add(n);
      if ((n.m_element ?? n.Element) === btn) return n;
      for (const child of n.m_rgChildren ?? []) {
        const hit = find(child);
        if (hit) return hit;
      }
      return null;
    };
    const node = find(tree?.Root ?? tree?.m_Root);
    return !!node?.BTakeFocus?.();
  } catch {
    return false;
  }
}

// État de la navigation manette de Steam : arbre actif (le QAM, ou le menu
// ouvert par-dessus) et élément qui a le focus. API interne, sous try/catch.
// (La classe CSS gpfocus n'est pas visible depuis le contexte du plugin :
// vérifié sur la BC-250, d'où le passage par l'arbre de navigation.)
function navState(): { tree: any; el: HTMLElement | null } {
  try {
    const nav = (window as any).FocusNavController;
    const ctx = nav?.GetActiveContext?.() ?? nav?.FindAnActiveContext?.();
    const tree = ctx?.m_LastActiveNavTree;
    const node = tree?.GetLastFocusedNode?.();
    return { tree, el: node?.m_element ?? node?.Element ?? null };
  } catch {
    return { tree: null, el: null };
  }
}

// À l'appui sur le menu, l'arbre actif est celui du panneau. Le menu ouvert,
// c'en est un autre ; quand le panneau redevient actif, le menu est fermé.
// Pendant la seconde qui suit, si Steam pose le focus hors de notre menu
// déroulant, on le lui rend (une fois).
// Le panneau se redessine pendant que le menu est ouvert : le bouton cliqué
// et son conteneur sont remplacés (vérifié sur la BC-250). On retrouve donc
// le menu déroulant par son identifiant (data-bc-dropdown = son libellé).
export function refocusAfterMenu(doc: Document | null, id: string,
                                 everyMs = 100, forMs = 60000, settleMs = 1000) {
  if (!doc) return;
  const current = () => [...doc.querySelectorAll("[data-bc-dropdown]")]
    .find(el => el.getAttribute("data-bc-dropdown") === id) as HTMLElement | undefined;
  const panel = navState().tree;
  if (!panel) return;
  const started = Date.now();
  let sawMenu = false;
  let back = 0;
  // Minuterie de la fenêtre du panneau (visible), pas du contexte du plugin :
  // celui-ci est une page d'arrière-plan dont Chromium freine les minuteries
  // (vérifié sur la BC-250 : plus aucun tour après la fermeture du menu).
  const win = doc.defaultView ?? window;
  pendingFocus.get(doc)?.();
  const stop = () => {
    win.clearInterval(timer);
    if (pendingFocus.get(doc) === stop) pendingFocus.delete(doc);
  };
  const timer = win.setInterval(() => {
    const now = Date.now();
    if (now - started > forMs) { stop(); return; }
    const { tree, el } = navState();
    if (tree !== panel) { sawMenu = true; return; }     // menu ouvert
    if (!sawMenu) return;                               // pas encore ouvert
    back ||= now;
    if (now - back > settleMs) { stop(); return; }
    const box = current();
    if (!box || (el && box.contains(el))) return;
    stop();
    const btn = box.querySelector("button, .DialogButton, [role=button]") as HTMLElement | null;
    if (btn && !takeNavFocus(btn)) btn.focus();
  }, everyMs);
  pendingFocus.set(doc, stop);
}

// Un seul écouteur par document (le panneau QAM ou la vue agrandie) : il
// survit aux redessins du panneau, contrairement à un écouteur posé sur un
// élément qui peut être remplacé.
const pendingFocus = new Map<Document, () => void>();
const watchedDocs = new Map<Document, EventListener>();
export function disposeDropdownFocus() {
  for (const stop of pendingFocus.values()) stop();
  pendingFocus.clear();
  for (const [doc, handler] of watchedDocs) doc.removeEventListener("click", handler, true);
  watchedDocs.clear();
}
function watchDocument(doc: Document | null | undefined) {
  if (!doc || watchedDocs.has(doc)) return;
  const handler: EventListener = (e) => {
    const box = (e.target as HTMLElement | null)?.closest?.("[data-bc-dropdown]");
    const id = box?.getAttribute("data-bc-dropdown");
    if (id) refocusAfterMenu(doc, id);
  };
  watchedDocs.set(doc, handler);
  doc.addEventListener("click", handler, true);
}

// Bouton de la liste (#32) : nom au-dessus, valeur sur toute la largeur, au lieu
// de la demi-ligne de Steam qui la coupait (« 720p … »). Le menu reste le sien.
const Btn = DialogButton as any, SteamDropdown = Dropdown as any;
const SelectButton = forwardRef<HTMLElement, any>(({ children, opened, arrowClassName, className, disabled, ...rest }, ref) => {
  const [focused, setFocused] = useState(false);
  const on = () => setFocused(true), off = () => setFocused(false);
  return <Btn {...rest} ref={ref} disabled={disabled} noFocusRing onFocus={on} onBlur={off} onGamepadFocus={on} onGamepadBlur={off}
    style={{ display: "flex", alignItems: "center", gap: 8, width: "100%", minWidth: 0, minHeight: 0, height: "auto",
      margin: 0, padding: "9px 11px", boxSizing: "border-box", borderRadius: 8, textAlign: "left", lineHeight: 1.3,
      fontSize: 13, fontWeight: 600, color: "#fff", background: "rgba(0,0,0,0.28)",
      border: "1px solid " + (opened ? "#9146ff" : "rgba(255,255,255,0.1)"), opacity: disabled ? 0.55 : 1,
      boxShadow: focused ? "0 0 0 2px #fff, 0 0 8px 1px #9146ff" : "none" }}>
    <span style={{ flex: 1, minWidth: 0, whiteSpace: "normal", overflowWrap: "anywhere" }}>{children}</span>
    <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" style={{ flexShrink: 0, opacity: 0.8 }}>
      <path d="M2 5l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  </Btn>;
});

export function FocusSafeDropdown(props: DropdownItemProps) {
  const box = useRef<HTMLDivElement | null>(null);
  const id = typeof props.label === "string" ? props.label : String(props.strDefaultLabel ?? "dropdown");
  const { label: _label, description, bottomSeparator: _separator, ...dropdown } = props;
  useEffect(() => { watchDocument(box.current?.ownerDocument); });
  return <div ref={box} data-bc-dropdown={id} style={{ width: "100%" }}>
    {props.label && <div style={{ fontSize: 12, color: "var(--bc-muted, rgba(255,255,255,0.65))", margin: "0 2px 5px" }}>{props.label}</div>}
    <SteamDropdown {...dropdown} aria-label={id} renderButton={SelectButton} />
    {description && <div style={{ fontSize: 11, color: "var(--bc-muted, rgba(255,255,255,0.65))", lineHeight: 1.4, margin: "5px 2px 0", overflowWrap: "anywhere" }}>{description}</div>}
  </div>;
}
