// #30 : capture du raccourci manette du clip (repris de Steamcord,
// src/voiceShortcut.ts, même auteur). Ici on ne fait QUE la capture, dans le
// QAM : pendant un jeu, Steam ne livre plus les boutons au frontend, c'est le
// backend (twitch_overlay/pad_watch.py) qui lit la manette pendant le live.
//
// RegisterForControllerInputMessages a changé de forme entre builds Steam :
// anciens = callback([{nA: id, bS: pressé}]) ; récents = (manette, id, pressé…).
// Les identifiants sont ceux d'EGamepadButton dans les deux cas.

// Boutons que le backend sait lire en jeu (pad_watch.HID_SUPPORTED_BUTTONS).
export const SUPPORTED = new Set([0, 1, 2, 3, 20, 21, 22, 23, 28, 29, 30, 31, 32, 33, 35, 36, 44, 45]);

// Anciens builds : croix en 4..7 ; on la ramène sur les ids récents (20..23).
const LEGACY_DPAD: Record<number, number> = { 4: 20, 5: 23, 6: 21, 7: 22 };

const NAMES: Record<number, string> = {
  0: "A", 1: "B", 2: "X", 3: "Y",
  20: "D-Up", 21: "D-Down", 22: "D-Left", 23: "D-Right",
  8: "Menu", 9: "View", 28: "LT", 29: "RT", 30: "LB", 31: "RB",
  32: "L5", 33: "R5", 34: "Guide", 35: "Select", 36: "Start",
  44: "L4", 45: "R4",
};

export function buttonsLabel(ids: number[]): string {
  return ids.map((b) => NAMES[b] || `BTN${b}`).join(" + ");
}

const GRACE_MS = 250;     // le A qui a cliqué « Définir » ne compte pas

// Attend un accord (un ou plusieurs boutons), validé au relâchement complet.
// null = délai dépassé ou API absente.
export function captureChord(timeoutMs = 10000): { promise: Promise<number[] | null>; cancel: () => void } {
  const Input = (window as any).SteamClient?.Input;
  let reg: any = null;
  let timer: any = null;
  let done: (v: number[] | null) => void = () => {};
  const held = new Set<number>();
  const pre = new Set<number>();
  const acc = new Set<number>();
  const start = Date.now();

  const finish = (v: number[] | null) => {
    if (timer) { clearTimeout(timer); timer = null; }
    try {
      if (typeof reg === "function") reg();
      else reg?.unregister?.();
    } catch { }
    reg = null;
    const d = done; done = () => {};
    d(v);
  };

  const onButton = (raw: number, down: boolean) => {
    const btn = LEGACY_DPAD[raw] ?? raw;
    if (down) {
      held.add(btn);
      if (Date.now() - start < GRACE_MS || pre.has(btn)) pre.add(btn);
      else acc.add(btn);
    } else {
      held.delete(btn);
      pre.delete(btn);
      if (acc.size && held.size === 0) finish([...acc].sort((a, b) => a - b));
    }
  };

  const promise = new Promise<number[] | null>((resolve) => {
    done = resolve;
    if (typeof Input?.RegisterForControllerInputMessages !== "function") {
      finish(null);
      return;
    }
    try {
      reg = Input.RegisterForControllerInputMessages((...args: any[]) => {
        try {
          const first = args[0];
          if (Array.isArray(first)) {
            for (const e of first) if (typeof e?.nA === "number") onButton(e.nA, !!e.bS);
          } else if (typeof args[1] === "number") {
            onButton(args[1], !!args[2]);
          }
        } catch (e) { console.warn("[BoneCast] clip shortcut capture failed:", e); }
      });
    } catch { finish(null); return; }
    timer = setTimeout(() => finish(null), timeoutMs);
  });
  return { promise, cancel: () => finish(null) };
}

type Capture = { promise: Promise<number[] | null>; cancel: () => void };

// Steam et la lecture directe de la manette (backend) écoutent le même accord.
// La lecture directe ne l'emporte que si elle voit des boutons que Steam ne
// transmet pas : palettes L4/R4 de la 8BitDo Ultimate 2C (#30).
export function pickChord(steam: number[] | null, direct: number[] | null): number[] | null {
  if (!direct?.length) return steam?.length ? steam : null;
  if (!steam?.length || steam.some((b) => !SUPPORTED.has(b))) return direct;
  return steam.every((b) => direct.includes(b)) ? direct : steam;
}

export async function captureEither(steam: Capture, direct: Capture, waitMs = 300): Promise<number[] | null> {
  let s: number[] | null = null;
  let d: number[] | null = null;
  const ps = steam.promise.then((v) => { s = v; return v; });
  const pd = direct.promise.then((v) => { d = v; return v; });
  // Une source muette ou indisponible ne met pas fin à l'attente de l'autre.
  const answered = (p: Promise<number[] | null>) =>
    new Promise<void>((ok) => { p.then((v) => { if (v?.length) ok(); }); });
  await Promise.race([answered(ps), answered(pd), Promise.all([ps, pd])]);
  await Promise.race([Promise.all([ps, pd]), new Promise((ok) => setTimeout(ok, waitMs))]);
  steam.cancel();
  direct.cancel();
  return pickChord(s, d);
}
