// Habillage commun du plugin, dans le style de la carte d'état (#32) : cartes
// arrondies, pastilles d'icône, textes pleine largeur. Les noms et les props sont
// ceux de @decky/ui : index.tsx n'a qu'à importer d'ici. Curseur et champ texte
// restent ceux de Steam (manette, clavier tactile), seul leur aspect change.
import { useState, type ReactNode } from "react";
import {
  DialogButton, PanelSection as SteamSection, SliderField as SteamSlider, TextField as SteamText,
  gamepadDialogClasses, gamepadSliderClasses, quickAccessControlsClasses,
} from "@decky/ui";
import { TWITCH, focusHalo } from "./Styled";
import { IcChevron } from "./Icons";

const Btn = DialogButton as any;
export const CARD = { background: "rgba(255,255,255,0.045)", border: "1px solid rgba(255,255,255,0.09)", borderRadius: 12 } as const;
export const FIELD = { background: "rgba(0,0,0,0.28)", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8 } as const;
export const MUTED = "var(--bc-muted, rgba(255,255,255,0.65))";

// Les classes de Steam changent à chaque mise à jour : on les lit, et une classe
// absente ne fait que laisser l'aspect d'origine.
function css(): string {
  // Steam donne parfois deux noms (« A- B- ») : un seul suffit, les deux ensemble
  // faisaient un sélecteur faux, ignoré sans erreur.
  const cls = (map: any, key: string) => (map?.[key] ? "." + String(map[key]).trim().split(/\s+/)[0] : ".bc-absent");
  const field = cls(gamepadDialogClasses, "Field"), track = cls(gamepadSliderClasses, "SliderTrack");
  const section = cls(quickAccessControlsClasses, "PanelSection"), handle = cls(gamepadSliderClasses, "SliderHandle");
  const row = cls(gamepadDialogClasses, "FieldChildrenWithIcon"), inner = cls(gamepadDialogClasses, "FieldChildrenInner");
  const labelRow = cls(gamepadDialogClasses, "FieldLabelRow"), label = cls(gamepadDialogClasses, "FieldLabel");
  return `
.bc-ui ${section}${section} { margin-top: 0; margin-bottom: 10px; padding-top: 0; padding-bottom: 0; }
/* Vue agrandie : les cartes s'alignent sur le titre, comme dans Steamcord. */
.necro-expanded-body .bc-ui ${section}${section} { padding-left: 0; padding-right: 0; }
.bc-slider ${handle}${handle} { background: #fff; }
.bc-slider .DialogSlider_Grabber { background: #fff; }
.bc-slider ${field}${field}${field} { padding: 6px 4px; margin: 0; background: transparent; border-radius: 8px; }
.bc-slider ${field}${field}${field}::after { display: none; }
/* Steam impose 270 px au contrôle : plus que l'intérieur de nos cartes (~244 px),
   la barre sortait de la carte et du panneau (#32). Sa règle passe par
   #QuickAccess-Menu : sans !important, la nôtre ne gagne jamais. */
.bc-slider { --slider-min-width: 0px; --gamepad-field-control-min-width: 0px; }
.bc-slider ${field}${field}${field} ${row} { min-width: 0 !important; max-width: 100%; width: 100%; flex: 1 1 auto; }
.bc-slider ${field}${field}${field} ${labelRow} { width: 100%; margin: 0; }
.bc-slider ${field}${field}${field} ${label} { display: none; }
.bc-slider ${field}${field}${field} ${inner} { min-width: 0 !important; max-width: 100%; flex: 1 1 auto; }
.bc-slider ${track}${track}, .bc-slider .SliderTrack.SliderTrack { --left-track-color: ${TWITCH}; }
.bc-slider .DialogSlider_Container { padding: 4px 0; margin: 0; background: transparent; }
.bc-slider .DialogSlider_Value { background: ${TWITCH}; }
.bc-text ${field}${field}${field} { padding: 0; margin: 0; background: transparent; }
.bc-text input.DialogTextInputBase.DialogTextInputBase { background: ${FIELD.background}; border: ${FIELD.border};
  border-radius: 8px; font-size: 13px; padding: 9px 11px; margin: 0; box-shadow: none; width: 100%; box-sizing: border-box; }
.bc-text input.DialogTextInputBase.DialogTextInputBase:focus { border-color: ${TWITCH}; }
.bc-text .DialogInput_Wrapper { margin: 0; }
/* Réglages d'accessibilité de Steam, transmis par ces deux requêtes. */
@media (prefers-contrast: more) {
  .bc-ui { --bc-muted: #fff; }
  .bc-ui .bc-card { background: #000 !important; border-color: #fff !important; }
  .bc-ui button.DialogButton, .bc-text input.DialogTextInputBase.DialogTextInputBase { border-color: #fff !important; }
  .bc-ui [role=switch] rect { stroke: #fff; stroke-width: 1.5; }
}
@media (prefers-reduced-motion: reduce) { .bc-ui, .bc-ui * { transition: none !important; } }`;
}
export const Kit = ({ children }: { children: ReactNode }) => <div className="bc-ui"><style>{css()}</style>{children}</div>;

// Bloc sans carte (carte d'état, onglets).
export const Plain = ({ children }: { children: ReactNode }) => <SteamSection>{children}</SteamSection>;

const Tile = ({ children }: { children: ReactNode }) => (
  <div aria-hidden="true" style={{ width: 26, height: 26, flexShrink: 0, borderRadius: 8, display: "flex", alignItems: "center",
    justifyContent: "center", fontSize: 13, color: "#c9a6ff", background: TWITCH + "33" }}>{children}</div>
);
// Une seule distance entre les blocs, au lieu de la marge variable de Steam.
const Card = ({ children }: { children: ReactNode }) => (
  <div className="bc-card" style={{ ...CARD, width: "100%", boxSizing: "border-box", padding: 11, color: "#fff",
    display: "flex", flexDirection: "column", gap: 10 }}>{children}</div>
);

export function PanelSection({ title, icon, children }: { title?: string; icon?: ReactNode; children?: ReactNode }) {
  return (
    <SteamSection><Card>
      {title && (
        <div style={{ display: "flex", alignItems: "center", gap: 9, fontSize: 14, fontWeight: 700 }}>
          {icon && <Tile>{icon}</Tile>}<span style={{ minWidth: 0 }}>{title}</span>
        </div>
      )}
      {children}
    </Card></SteamSection>
  );
}
export const PanelSectionRow = ({ children }: { children?: ReactNode }) => (
  <div style={{ width: "100%", minWidth: 0 }}>{children}</div>
);

// Bouton nu avec l'anneau de focus du plugin ; base des contrôles ci-dessous.
function Press({ style, children, color = TWITCH, ...rest }: any) {
  const [focused, setFocused] = useState(false);
  const on = () => setFocused(true), off = () => setFocused(false);
  return (
    <Btn noFocusRing {...rest} onFocus={on} onBlur={off} onGamepadFocus={on} onGamepadBlur={off}
      style={{ display: "block", width: "100%", minWidth: 0, minHeight: 0, height: "auto", margin: 0, padding: 0,
        boxSizing: "border-box", color: "#fff", background: "transparent", borderRadius: 8, textAlign: "left",
        lineHeight: 1.3, whiteSpace: "normal", ...style, ...focusHalo(color, focused, 1) }}>
      {children}
    </Btn>
  );
}

const Switch = ({ on }: { on: boolean }) => (
  <svg viewBox="0 0 38 22" width="38" height="22" aria-hidden="true" style={{ flexShrink: 0 }}>
    <rect width="38" height="22" rx="11" fill={on ? TWITCH : "rgba(255,255,255,0.18)"} />
    <circle cx={on ? 27 : 11} cy="11" r="8" fill={on ? "#fff" : "#c3cad1"} />
  </svg>
);

export function ToggleField({ label, description, checked, disabled, onChange }: {
  label: ReactNode; description?: ReactNode; checked: boolean; disabled?: boolean;
  onChange: (value: boolean) => void; bottomSeparator?: string;
}) {
  return (
    <Press role="switch" aria-checked={!!checked} disabled={disabled} onClick={() => onChange(!checked)}
      style={{ padding: "5px 2px", opacity: disabled ? 0.5 : 1 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <div style={{ flex: 1, minWidth: 0, fontSize: 13, fontWeight: 600 }}>{label}</div>
        <Switch on={!!checked} />
      </div>
      {description && <div style={{ fontSize: 11, color: MUTED, marginTop: 4, fontWeight: 400, lineHeight: 1.4 }}>{description}</div>}
    </Press>
  );
}

// Réglages repliés : toute la ligne s'ouvre et se referme, le contenu reste dans la carte.
export function Fold({ title, icon, open, onToggle, children }: {
  title: string; icon?: ReactNode; open: boolean; onToggle: (value: boolean) => void; children?: ReactNode;
}) {
  return (
    <SteamSection><Card>
      <Press aria-expanded={open} onClick={() => onToggle(!open)} style={{ padding: 2 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 9, fontSize: 14, fontWeight: 700 }}>
          {icon && <Tile>{icon}</Tile>}<span style={{ flex: 1, minWidth: 0 }}>{title}</span>
          <IcChevron style={{ fontSize: 13, opacity: 0.8, marginRight: 4, transform: open ? "rotate(180deg)" : "none" }} />
        </div>
      </Press>
      {open && children}
    </Card></SteamSection>
  );
}

export const Label = ({ children }: { children: ReactNode }) => (
  <div style={{ fontSize: 12, color: MUTED, margin: "0 2px 5px" }}>{children}</div>
);

// « Débit vidéo 4500 kbps » → nom à gauche, valeur à droite. Sans chiffre à la
// fin (ou sans espace, en japonais par exemple), le texte reste entier.
export function splitValue(label: string): [string, string] {
  const m = /^(.*\S)[\s:：]+(-?\d[\d.,]*\s?[^\s\d]{0,5})$/.exec(label);
  return m ? [m[1].replace(/\s*[:：]$/, ""), m[2]] : [label, ""];
}
export function SliderField({ label, ...rest }: any) {
  const [name, value] = typeof label === "string" ? splitValue(label) : [label, ""];
  return (
    <div className="bc-slider">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 8, margin: "0 2px" }}>
        <span style={{ minWidth: 0, fontSize: 12, color: value ? MUTED : "#fff" }}>{name}</span>
        {value && <span style={{ flexShrink: 0, fontSize: 13, fontWeight: 700 }}>{value}</span>}
      </div>
      <SteamSlider {...rest} aria-label={typeof label === "string" ? label : undefined} bottomSeparator="none" />
    </div>
  );
}

export function TextField({ label, ...rest }: any) {
  return (
    <div className="bc-text">
      {label && <Label>{label}</Label>}
      <SteamText {...rest} aria-label={typeof label === "string" ? label : undefined} />
    </div>
  );
}
