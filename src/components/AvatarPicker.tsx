// #18 : choix des 2 à 4 images PNG de l'avatar (au repos / parle, et les mêmes
// les yeux fermés). BoneCast garde sa propre copie des images.
import { useEffect, useState } from "react";
import { Focusable } from "@decky/ui";
import { call, openFilePicker } from "@decky/api";
import { MUTED } from "./Kit";
import { ActionCard, DANGER, TWITCH } from "./Styled";
import { t } from "../i18n";

const SLOTS = ["idle", "talk", "idle_blink", "talk_blink"] as const;
type Slot = typeof SLOTS[number];
type Avatar = { images: Partial<Record<Slot, string>>; ready: boolean };
const ERRORS: Record<string, string> = { not_png: "avatar_not_png", too_big: "avatar_too_big" };

export function AvatarPicker({ onReady }: { onReady?: (ready: boolean) => void }) {
  const [av, setAv] = useState<Avatar>({ images: {}, ready: true });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const apply = (r: any) => {
    if (r?.images) { setAv({ images: r.images, ready: !!r.ready }); onReady?.(!!r.ready); }
  };
  useEffect(() => { call<[], any>("get_avatar").then(apply).catch(() => {}); }, []);

  const store = async (slot: Slot, path: string) => {
    setBusy(true); setMsg("");
    try {
      const r: any = await call<[string, string], any>("set_avatar_image", slot, path);
      if (r?.ok) apply(r); else setMsg(t(ERRORS[r?.error] || "avatar_failed"));
    } catch { setMsg(t("avatar_failed")); } finally { setBusy(false); }
  };
  const choose = async (slot: Slot) => {
    let path = "";
    try {
      const home = await call<[], any>("get_home").catch(() => "");
      const r: any = await openFilePicker(0, home || "/home", true, true, undefined, ["png"], false, false);
      path = r?.realpath || r?.path || "";
    } catch { return; }                        // sélecteur fermé sans choisir
    if (path) await store(slot, path);
  };

  return (
    <div>
      {[SLOTS.slice(0, 2), SLOTS.slice(2)].map(row => (
        <Focusable key={row[0]} flow-children="horizontal" style={{ display: "flex", gap: 8, marginBottom: 8 }}>
          {row.map(slot => {
            const src = av.images[slot];
            return (
              <div key={slot} style={{ flex: "1 1 0", minWidth: 0 }}>
                <ActionCard color={TWITCH} disabled={busy} onClick={() => choose(slot)}>
                  <div style={{ width: "100%", minWidth: 0 }}>
                    <div style={{ height: 64, display: "flex", alignItems: "center", justifyContent: "center" }}>
                      {src ? <img src={src} alt="" style={{ maxWidth: "100%", maxHeight: 64, objectFit: "contain" }} />
                        : <span aria-hidden="true" style={{ fontSize: 24, opacity: 0.55 }}>+</span>}
                    </div>
                    <div style={{ fontSize: 11, lineHeight: 1.3, marginTop: 4, whiteSpace: "normal", overflowWrap: "anywhere" }}>
                      {t("avatar_" + slot)}
                    </div>
                    {slot.endsWith("_blink") && !src &&
                      <div style={{ fontSize: 10, color: MUTED }}>{t("avatar_optional")}</div>}
                  </div>
                </ActionCard>
                {src && (
                  <div style={{ marginTop: 4 }}>
                    <ActionCard color={DANGER} disabled={busy} onClick={() => store(slot, "")}>
                      <span style={{ fontSize: 11, whiteSpace: "normal" }}>{t("avatar_remove")}</span>
                    </ActionCard>
                  </div>
                )}
              </div>
            );
          })}
        </Focusable>
      ))}
      {(msg || !av.ready) && (
        <div role="status" style={{ fontSize: 11, lineHeight: 1.4, color: msg ? "#ff8a80" : MUTED }}>
          {msg || t("avatar_need")}
        </div>
      )}
    </div>
  );
}
