// #32 (numeraltrace) : cadre d'état du menu — live, micro, webcam — et santé du
// live. Fonctions pures, sans React ni traduction : testées à part.
export const HEALTH_COLORS = { ok: "#4caf50", warn: "#ffb300", bad: "#f44336" } as const;
export type HealthLevel = keyof typeof HEALTH_COLORS;
// « off » = gris : rien à signaler (hors live, ou micro/webcam pas utilisés).
export type StatusLevel = HealthLevel | "off";
export type StatusCell = { key: string; level: StatusLevel };

// « Problème » = le live en souffre déjà ; « À vérifier » = à surveiller.
export function healthLevel(h: any): HealthLevel {
  if (!h?.has_data) return "warn";
  if (h.stale) return "bad";
  const a = h.audio || {};
  let bad = false, warn = false;
  if (typeof h.speed === "number") {
    if (h.speed < 0.9) bad = true;
    else if (h.speed < 0.97) warn = true;
  }
  if (typeof h.drop_rate === "number") {
    if (h.drop_rate > 1) bad = true;
    else if (h.drop_rate > 0.1) warn = true;
  }
  if (a.game === false || (a.mic && a.mic.attached === false && !a.mic.muted)) warn = true;
  const cpuTotal = typeof h.cpu === "number" ? h.cpu / (h.cpu_cores || 1) : null;
  if ((cpuTotal != null && cpuTotal > 90) || (typeof h.gpu === "number" && h.gpu > 97)) warn = true;
  return bad ? "bad" : warn ? "warn" : "ok";
}

// Plateforme qui occupe le live (reconnexion comprise) : c'est elle que l'onglet
// Live doit montrer. « record » = enregistrement seul, sans plateforme.
export function activePlatform(s: any): string | null {
  if (s?.streaming) return s.record_only ? "record" : s.platform || null;
  return s?.resuming || null;
}

// s = get_stream_status, h = get_stream_health, c = get_webcam.
export function statusCells(s: any, h: any, c: any): { stream: StatusCell; dot: StatusLevel; mic: StatusCell; cam: StatusCell } {
  const na: StatusCell = { key: "status_na", level: "off" };
  if (!s?.streaming) {
    const resuming = !!s?.resuming;
    return {
      stream: { key: resuming ? "status_reconnecting" : "status_offline", level: resuming ? "warn" : "off" },
      dot: resuming ? "warn" : "off", mic: na, cam: na,
    };
  }
  const audio = h?.live ? h.audio : null;
  const mic: StatusCell = !s.mic ? { key: "status_unused", level: "off" }
    : s.mic_muted ? { key: "health_mic_muted", level: "bad" }
    : audio?.mic?.attached === false ? { key: "health_sound_none", level: "bad" }
    : { key: "status_capturing", level: "ok" };
  const cam: StatusCell = !c?.settings?.on ? { key: "status_unused", level: "off" }
    : !c.live || c.lost ? { key: "health_sound_none", level: "bad" }
    : s.brb ? { key: "status_hidden", level: "warn" }
    : { key: "status_capturing", level: "ok" };
  return {
    // Le nom de la plateforme remplace status_live à l'affichage.
    stream: { key: s.record_only ? "status_recording" : "status_live", level: "ok" },
    dot: healthLevel(h), mic, cam,
  };
}
