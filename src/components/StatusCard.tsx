// #32 : carte d'état en haut du menu. Affichage seul : les textes arrivent déjà
// traduits, les couleurs viennent de liveStatus.
import type { ReactNode } from "react";
import { FaTwitch, FaYoutube } from "react-icons/fa";
import { IcBroadcast, IcCam, IcCamOff, IcMic, IcMicMute, IcRecord } from "./Icons";
import { MUTED } from "./Kit";
import { CUSTOM, DANGER, TWITCH, YOUTUBE } from "./Styled";
import { HEALTH_COLORS, StatusLevel } from "../liveStatus";

const GREY = "#8b98a5";
const tone = (level: StatusLevel) => (level === "off" ? GREY : HEALTH_COLORS[level]);

const Tile = ({ size, color, filled, children }: { size: number; color: string; filled?: boolean; children: ReactNode }) => (
  <div aria-hidden="true" style={{ width: size, height: size, flexShrink: 0, borderRadius: size / 3.4, display: "flex",
    alignItems: "center", justifyContent: "center", fontSize: Math.round(size * 0.5),
    color: filled ? "#fff" : color, background: filled ? color : color + "26" }}>
    {children}
  </div>
);

function Source({ label, text, level, on, off }: { label: string; text: string; level: StatusLevel; on: ReactNode; off: ReactNode }) {
  const color = tone(level);
  return (
    <div style={{ flex: "1 1 0", minWidth: 0, display: "flex", alignItems: "center", gap: 8, padding: "7px 8px",
      boxSizing: "border-box", borderRadius: 8, background: "rgba(255,255,255,0.05)" }}>
      <Tile size={28} color={color}>{level === "ok" ? on : off}</Tile>
      <div style={{ minWidth: 0, lineHeight: 1.25 }}>
        <div style={{ fontSize: 10, color: MUTED }}>{label}</div>
        <div style={{ fontSize: 12, fontWeight: 600, color: level === "off" ? "rgba(255,255,255,0.75)" : color,
          overflowWrap: "anywhere" }}>{text}</div>
      </div>
    </div>
  );
}

export type StatusCardProps = {
  mode: "offline" | "live" | "record" | "reconnecting";
  platform?: string | null;
  title: string; detail: string;
  health: StatusLevel; healthText: string;
  mic: { label: string; text: string; level: StatusLevel };
  cam: { label: string; text: string; level: StatusLevel };
  micDevice?: string | null;                 // #33 : micro réellement capté
};
export function StatusCard({ mode, platform, title, detail, health, healthText, mic, cam, micDevice }: StatusCardProps) {
  const onAir = mode === "live" || mode === "record";
  const accent = mode === "offline" ? GREY : mode === "record" ? DANGER
    : platform === "youtube" ? YOUTUBE : platform === "custom" ? CUSTOM : TWITCH;
  const icon = mode === "offline" ? <IcBroadcast /> : mode === "record" ? <IcRecord />
    : platform === "youtube" ? <FaYoutube /> : platform === "custom" ? <IcBroadcast /> : <FaTwitch />;
  return (
    <div className="bc-card" style={{ width: "100%", boxSizing: "border-box", padding: 10, borderRadius: 12, color: "#fff",
      background: "rgba(255,255,255,0.045)", border: `1px solid ${onAir ? accent + "80" : "rgba(255,255,255,0.09)"}` }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <Tile size={38} color={accent} filled={mode !== "offline"}>{icon}</Tile>
        <div style={{ flex: 1, minWidth: 0, lineHeight: 1.3 }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
            <div style={{ minWidth: 0, fontSize: 15, fontWeight: 700 }}>{title}</div>
            {healthText && (
              <div style={{ flexShrink: 0, display: "flex", alignItems: "center", gap: 5, padding: "2px 8px", borderRadius: 10,
                fontSize: 11, fontWeight: 600, color: tone(health), background: tone(health) + "26" }}>
                <svg viewBox="0 0 8 8" width="8" height="8" aria-hidden="true"><circle cx="4" cy="4" r="4" fill="currentColor" /></svg>
                {healthText}
              </div>
            )}
          </div>
          <div style={{ fontSize: 11, color: MUTED, overflowWrap: "anywhere" }}>{detail}</div>
        </div>
      </div>
      <div style={{ display: "flex", gap: 6, marginTop: 9 }}>
        <Source {...mic} on={<IcMic />} off={<IcMicMute />} />
        <Source {...cam} on={<IcCam />} off={<IcCamOff />} />
      </div>
      {micDevice && (
        <div style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 7, fontSize: 11, color: MUTED }}>
          <span aria-hidden="true" style={{ display: "flex", flexShrink: 0 }}><IcMic /></span>
          <span style={{ minWidth: 0, overflowWrap: "anywhere" }}>{micDevice}</span>
        </div>
      )}
    </div>
  );
}
