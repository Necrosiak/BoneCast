import { useCallback, useEffect, useRef, useState } from "react";
// #25 : menu déroulant de Decky qui rend le focus manette à son bouton après
// un choix (voir components/FocusSafeDropdown.tsx). Le composant maison de la
// 0.8.7 (components/SettingDropdown.tsx) n'est plus utilisé.
import { FocusSafeDropdown as DropdownItem, disposeDropdownFocus } from "./components/FocusSafeDropdown";
import {
  staticClasses,
  DialogButton,
  Focusable,
  NavEntryPositionPreferences,
  Router,
  Navigation,
  ConfirmModal,
  showModal,
  ModalRoot,
} from "@decky/ui";
import { definePlugin, call, routerHook } from "@decky/api";
import { FaTwitch, FaYoutube } from "react-icons/fa";
import {
  BoneCastIcon, IcBroadcast, IcChat, IcController, IcFilm, IcGear, IcGithub, IcHealth, IcKey, IcSliders,
  IcPause, IcPlay, IcRecord, IcStop, IcCam, IcInfo, IcPeople, IcSound, IcTv, IcUpdate,
  IcLogout, IcMic, IcMicMute, IcRefresh, IcSave, IcSend,
} from "./components/Icons";
import { CARD, Fold, Kit, MUTED, PanelSection, PanelSectionRow, Plain, SliderField, TextField, ToggleField } from "./components/Kit";
import { AvatarPicker } from "./components/AvatarPicker";
import { StatusCard } from "./components/StatusCard";
import { focusHalo, ActionCard, TWITCH, TWITCH_TEXT, YOUTUBE, CUSTOM, DANGER } from "./components/Styled";
import { t, currentLocale } from "./i18n";
import { deferredView } from "./deferredView";
import { HEALTH_COLORS, activePlatform, healthLevel, statusCells } from "./liveStatus";
import { ExpandedFrame, ExpandedSection } from "./ExpandedFrame";
import { menuEntryEnabled, patchMenu, setMenuEntryEnabled } from "./menuEntry";
import { clearClickableNotifications, notifyClickable } from "./clickableNotify";
import { buttonsLabel, captureChord, captureEither, SUPPORTED as PAD_SUPPORTED } from "./clipShortcut";

const B = DialogButton as any;
const EyeIcon = () => <svg viewBox="0 0 24 24" width="13" height="13" fill="none"
  stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
  aria-hidden="true"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z" /><circle cx="12" cy="12" r="2.5" /></svg>;

// Onglets (#32) : rangée principale = sélecteur dans une carte, actif plein ;
// seconde rangée plus légère, pour qu'on voie laquelle dépend de l'autre.
const TabBtn = ({ active, focused, sub, onClick, onFocus, onBlur, children }: any) => (
  <B role="tab" aria-selected={!!active} noFocusRing onClick={onClick} onFocus={onFocus} onBlur={onBlur} onGamepadFocus={onFocus} onGamepadBlur={onBlur}
    style={{
      flex: "1 1 0", minWidth: 0, margin: 0, padding: sub ? "7px 2px" : "9px 2px", minHeight: 0, height: "auto",
      boxSizing: "border-box", display: "flex", alignItems: "center", justifyContent: "center", gap: 5,
      fontSize: sub ? 11.5 : 12, lineHeight: 1.2, whiteSpace: "nowrap", borderRadius: 9, fontWeight: active ? (sub ? 600 : 700) : 500,
      color: active || focused ? "#fff" : "rgba(255,255,255,0.65)",
      background: active ? (sub ? TWITCH + "40" : TWITCH) : "transparent",
      ...focusHalo(TWITCH, focused, 1),
    }}>
    {children}
  </B>
);

// Rangée d'onglets = UN arrêt de nav vertical (gauche/droite circule entre les onglets).
const TabRow = ({ sub, children }: any) => (
  <Focusable role="tablist" flow-children="row" navEntryPreferPosition={NavEntryPositionPreferences.MAINTAIN_X}
    style={{ display: "flex", gap: 3, marginTop: sub ? 6 : 10, width: "100%", boxSizing: "border-box",
      ...(sub ? { padding: "0 3px" } : { ...CARD, padding: 3 }) }}>
    {children}
  </Focusable>
);

// Champ de titre isolé (#2) : son brouillon vit ici, si bien qu'une frappe ne
// redessine que ce champ, pas toute la section Live (contrôles du stream,
// réglages, sondages). Avec le clavier tactile du Deck, ces rendus lourds à
// chaque caractère faisaient trembler le champ et perdre des frappes.
function TitleEditor({ placeholder, color, onSave }: {
  placeholder: string; color: string; onSave: (value: string) => void;
}) {
  const [draft, setDraft] = useState("");
  return (
    <>
      <PanelSectionRow>
        <TextField label={t("title_label")} value={draft} placeholder={placeholder}
          onChange={(e: any) => setDraft(e?.target?.value ?? "")} />
      </PanelSectionRow>
      <PanelSectionRow>
        <ActionCard color={color} disabled={!draft} onClick={() => { onSave(draft); setDraft(""); }}>
          <IcSave /> {t("save_title")}
        </ActionCard>
      </PanelSectionRow>
    </>
  );
}

// Raccourci manette (#30 clip, #24 webcam plein écran) : capture, effacement et
// message d'erreur. `save` reçoit la liste des boutons ([] = effacer).
function ShortcutSetting({ label, desc, buttons, color, save }: {
  label: string; desc: string; buttons: number[]; color: string; save: (ids: number[]) => Promise<any>;
}) {
  const [capturing, setCapturing] = useState(false);
  const [msg, setMsg] = useState("");
  const store = async (ids: number[]) => {
    const r = await save(ids);
    if (!r?.ok) setMsg(r?.error === "unsupported" ? t("clip_shortcut_unsupported", { b: buttonsLabel(ids) })
      : r?.error === "taken" ? t("shortcut_taken") : t("err_generic"));
  };
  return (
    <>
      <PanelSectionRow>
        <div style={{ fontSize: 12, color: "#fff" }}>
          {label} : <b>{capturing ? t("clip_shortcut_press")
            : buttons.length ? buttonsLabel(buttons) : t("clip_shortcut_none")}</b>
        </div>
        <div style={{ fontSize: 10, opacity: 0.6, color: "#fff", marginTop: 2 }}>{desc}</div>
      </PanelSectionRow>
      <PanelSectionRow>
        <Focusable flow-children="row" navEntryPreferPosition={NavEntryPositionPreferences.MAINTAIN_X} style={{ display: "flex", gap: 6, width: "100%" }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <ActionCard color={color} disabled={capturing} onClick={async () => {
              setMsg(""); setCapturing(true);
              const ids = await captureEither(captureChord(), {
                promise: call<[], any>("capture_pad_chord").then((r) => r?.buttons || []).catch(() => []),
                cancel: () => { call<[], any>("cancel_pad_chord").catch(() => {}); },
              });
              setCapturing(false);
              if (!ids) { setMsg(t("clip_shortcut_timeout")); return; }
              if (ids.length > 4 || ids.some((b) => !PAD_SUPPORTED.has(b))) {
                setMsg(t("clip_shortcut_unsupported", { b: buttonsLabel(ids) }));
                return;
              }
              await store(ids);
            }}>
              {capturing ? "…" : t("clip_shortcut_set")}
            </ActionCard>
          </div>
          {buttons.length > 0 && !capturing && (
            <div style={{ flex: 1, minWidth: 0 }}>
              <ActionCard color={DANGER} onClick={() => { setMsg(""); store([]); }}>{t("custom_clear")}</ActionCard>
            </div>
          )}
        </Focusable>
      </PanelSectionRow>
      {msg && <PanelSectionRow><div role="status" style={{ fontSize: 11, color: "#fff" }}>{msg}</div></PanelSectionRow>}
    </>
  );
}

// ── Réglages TWITCH : login OAuth + titre + clips ────────────────────────────
function TwitchSection({ onChange }: { onChange: () => void }) {
  const [loggedIn, setLoggedIn] = useState(false);
  const [expired, setExpired] = useState(false);       // session à refaire
  const [login, setLogin] = useState("");
  const [keySet, setKeySet] = useState(false);
  const [title, setTitle] = useState("");
  const [gameName, setGameName] = useState("");
  const [clipLen, setClipLen] = useState(30);          // #30 : durée des clips
  const [shortcut, setShortcut] = useState<number[]>([]);   // #30 : raccourci manette
  // device flow
  const [authing, setAuthing] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);
  const [authCode, setAuthCode] = useState("");
  const [authMsg, setAuthMsg] = useState("");
  const refresh = () =>
    call<[], any>("get_config").then((c: any) => {
      setLoggedIn(!!c?.logged_in); setLogin(c?.login || "");
      setExpired(!!c?.session_expired);
      setKeySet(!!c?.key_set);
      if (typeof c?.title === "string") setTitle(c.title);
      if (typeof c?.game_name === "string") setGameName(c.game_name);
      if (typeof c?.clip_duration === "number") setClipLen(c.clip_duration);
      setShortcut(c?.clip_shortcut?.enabled ? (c.clip_shortcut.buttons || []) : []);
    }).catch(() => {});

  useEffect(() => { refresh(); }, []);

  // Poll le backend tant qu'on attend l'autorisation Twitch (device flow).
  useEffect(() => {
    if (!authing) return;
    const id = setInterval(async () => {
      try {
        const r: any = await call("auth_poll");
        if (r?.status === "ok") {
          setAuthing(false); setAuthCode(""); setAuthMsg(t("auth_connected"));
          refresh(); onChange();
        } else if (["expired", "denied", "error"].includes(r?.status)) {
          setAuthing(false); setAuthCode("");
          setAuthMsg(r.status === "expired" ? t("auth_expired")
                   : r.status === "denied" ? t("auth_denied") : t("auth_error"));
        }
      } catch { /* on continue à poller */ }
    }, 5000);
    return () => clearInterval(id);
  }, [authing]); // eslint-disable-line react-hooks/exhaustive-deps

  const startAuth = async () => {
    setAuthBusy(true); setAuthMsg("");
    try {
      const r: any = await call("auth_start");
      if (r?.ok) { setAuthCode(r.user_code || ""); setAuthing(true); }
      else setAuthMsg("⚠️ " + (r?.error || t("err_generic")));
    } finally { setAuthBusy(false); }
  };
  const saveTitle = (value: string) =>
    call<[string], any>("set_title", value)
      .then(() => { setTitle(value); refresh(); }).catch(() => {});

  if (!loggedIn || expired) {
    return (
      <>
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.75, color: "#fff", marginBottom: 4 }}>
            {expired ? t("login_expired") : t("login_intro")}
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <ActionCard color={TWITCH} active disabled={authBusy || authing} onClick={startAuth}>
            <FaTwitch style={{ verticalAlign: "-0.125em" }} /> {authing ? t("login_waiting") : authBusy ? "…" : t("login_button")}
          </ActionCard>
        </PanelSectionRow>
        {authCode && (
          <PanelSectionRow>
            <div style={{ fontSize: 12, color: "#fff", lineHeight: 1.6, border: `1px solid ${TWITCH}`, borderRadius: 8, padding: 10, textAlign: "center" }}>
              {t("go_to")} <span style={{ color: TWITCH_TEXT, fontWeight: 700 }}>twitch.tv/activate</span> {t("and_enter")}
              <div style={{ fontSize: 22, fontWeight: 800, letterSpacing: 4, marginTop: 4 }}>{authCode}</div>
            </div>
          </PanelSectionRow>
        )}
        {authMsg && <PanelSectionRow><div style={{ fontSize: 11, color: "#fff" }}>{authMsg}</div></PanelSectionRow>}
      </>
    );
  }

  return (
    <>
      <PanelSectionRow>
        <div style={{ fontSize: 13, color: TWITCH_TEXT, fontWeight: 700 }}>
          <FaTwitch style={{ verticalAlign: "-0.125em" }} /> {login ? "@" + login : t("connected")}
        </div>
      </PanelSectionRow>
      <TitleEditor placeholder={title || t("title_placeholder")} color={TWITCH} onSave={saveTitle} />
      <PanelSectionRow>
        <div style={{ fontSize: 11, opacity: 0.75, color: "#fff" }}>
          <IcController /> {t("category_auto")}{gameName ? ` : ${gameName}` : " " + t("category_detect")}
        </div>
      </PanelSectionRow>
      {/* #30 : durée des clips créés par le bouton Clip (Twitch : 5 à 60 s). */}
      <PanelSectionRow>
        <DropdownItem label={t("clip_length")} selectedOption={clipLen}
          rgOptions={[15, 30, 45, 60].map((s) => ({ data: s, label: t("clip_seconds", { s }) }))}
          onChange={(e: any) => {
            setClipLen(e.data);
            call<[number], any>("set_clip_duration", e.data).catch(() => {});
          }} />
      </PanelSectionRow>
      {/* #30 : raccourci manette du clip, lu pendant le jeu par le backend. */}
      <ShortcutSetting label={t("clip_shortcut")} desc={t("clip_shortcut_desc")} color={TWITCH} buttons={shortcut}
        save={async (ids) => {
          const r: any = await call<[any], any>("set_clip_shortcut", { buttons: ids }).catch(() => null);
          if (r?.ok) setShortcut(ids.length ? r.clip_shortcut?.buttons || ids : []);
          return r;
        }} />
      {!keySet && (
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.6, color: "#fff" }}>
            <IcKey /> {t("key_fetching")}
          </div>
        </PanelSectionRow>
      )}
    </>
  );
}

// ── Contrôles du live, un exemplaire PAR plateforme ──────────────────────────
// Twitch et YouTube ont chacun le leur (réglages compris). Le backend n'accepte
// qu'un live à la fois : si l'autre plateforme est à l'antenne, on l'affiche et
// le bouton reste bloqué au lieu d'échouer.
// Panneau de santé du live (#16, idée et code de dreemur-e) : débit réel,
// images/s, images perdues, charge de l'encodeur et son capté. Les chiffres
// viennent de ffmpeg (-progress) et de PulseAudio, relevés par le backend ; ici
// on les affiche, toutes les 2 s tant que le menu est ouvert, avec un voyant.
const ENC_NAMES: Record<string, string> = { vaapi: "VAAPI", nvenc: "NVENC", software: "x264" };
const hNum = (v: any, d = 0) => (typeof v === "number" && isFinite(v) ? v.toFixed(d) : "–");

function fmtUptime(sec: number): string {
  const s = Math.max(0, Math.floor(sec || 0));
  const hh = Math.floor(s / 3600), mm = Math.floor((s % 3600) / 60), ss = s % 60;
  const two = (n: number) => String(n).padStart(2, "0");
  return hh ? `${hh}:${two(mm)}:${two(ss)}` : `${mm}:${two(ss)}`;
}

//
// Un seul relevé pour tout le menu (cadre d'état, onglet Live, santé) : la santé
// interroge PulseAudio, inutile de la demander deux fois.
type Feed = { status: any; health: any; cam: any; levels: number[] };
let feed: Feed = { status: null, health: null, cam: null, levels: [] };
const feedSubs = new Set<(f: Feed) => void>();
let feedTimer: ReturnType<typeof setInterval> | null = null;
let feedBusy = false;
async function pollFeed() {
  if (feedBusy) return;
  feedBusy = true;
  try {
    const status: any = await call<[], any>("get_stream_status");
    const [health, cam] = await Promise.all([
      status?.streaming ? call<[], any>("get_stream_health").catch(() => null) : null,
      status?.streaming ? call<[], any>("get_webcam").catch(() => null) : null,
    ]);
    const db = health?.audio?.level_db;        // dernières crêtes du son du jeu (≈ 8 s)
    const levels = typeof db === "number" ? [...feed.levels, db].slice(-4)
      : health?.audio?.game !== true ? [] : feed.levels;
    feed = { status, health, cam, levels };
    feedSubs.forEach(fn => fn(feed));
  } catch { /* prochain tour */ } finally { feedBusy = false; }
}
function useFeed(): Feed {
  const [value, set] = useState(feed);
  useEffect(() => {
    feedSubs.add(set);
    if (!feedTimer) { pollFeed(); feedTimer = setInterval(pollFeed, 2000); }
    else set(feed);
    return () => {
      feedSubs.delete(set);
      if (!feedSubs.size && feedTimer) { clearInterval(feedTimer); feedTimer = null; }
    };
  }, []);
  return value;
}

// #32 : carte d'état en haut du menu, visible dans tous les onglets.
function StatusBox() {
  const { status, health, cam } = useFeed();
  const [{ platform }] = useSelection();
  const st = statusCells(status, health, cam);
  const live = st.stream.key === "status_live", rec = st.stream.key === "status_recording";
  const resuming = st.stream.key === "status_reconnecting";
  const on = live ? status?.platform : resuming ? status?.resuming : null;
  const short = (p: any) => p === "custom" ? "RTMP" : platformName(p);
  const stats = health?.live ? [
    fmtUptime(health.uptime),
    typeof health.kbps === "number" ? `${Math.round(health.kbps).toLocaleString()} kb/s` : "",
  ].filter(Boolean).join(" · ") : "";
  return <StatusCard
    mode={live ? "live" : rec ? "record" : resuming ? "reconnecting" : "offline"} platform={on}
    title={t(live ? "status_on_air" : st.stream.key)}
    detail={live ? [short(on), stats].filter(Boolean).join(" · ") : rec ? stats || t("health_waiting") : resuming ? short(on)
      : short(isStreamPlatform(platform) ? platform : lastStreamPlatform())}
    health={st.dot} healthText={live || rec ? t("health_" + st.dot) : ""}
    mic={{ label: t("health_mic"), text: t(st.mic.key), level: st.mic.level }}
    cam={{ label: t(cam?.live_source === "avatar" ? "sec_avatar" : "sec_webcam"), text: t(st.cam.key), level: st.cam.level }}
    micDevice={live || rec ? health?.audio?.mic?.device : null} />;
}

function HealthPanel() {
  const { health: h, levels } = useFeed();
  if (!h?.live) return null;
  const lvl = levels.length ? Math.max(...levels) : null;
  const level = healthLevel(h);
  const color = HEALTH_COLORS[level];
  const row = (label: string, value: string, valueColor?: string) => (
    <div key={label} style={{ display: "flex", justifyContent: "space-between", gap: 8, fontSize: 11, color: "#fff", marginTop: 3 }}>
      <span style={{ opacity: 0.7 }}>{label}</span>
      <span style={{ fontWeight: 700, textAlign: "right", color: valueColor || "#fff" }}>{value}</span>
    </div>
  );
  const a = h.audio || {};
  let sound = "…", soundColor: string | undefined;
  if (a.game === true) {
    if (lvl != null && lvl < -60) sound = t("health_sound_silent");
    else {
      sound = t("health_sound_ok") + (lvl != null ? ` (${Math.round(lvl)} dB)` : "");
      soundColor = HEALTH_COLORS.ok;
    }
  } else if (a.game === false) {
    sound = t("health_sound_none");
    soundColor = HEALTH_COLORS.bad;
  }
  const mic = a.mic
    ? (a.mic.muted ? t("health_mic_muted") : a.mic.attached === false ? t("health_sound_none")
      : t("health_mic_on") + (typeof a.mic.level_db === "number" ? ` (${Math.round(a.mic.level_db)} dB)` : ""))
    : t("health_mic_off");
  const cpuTotal = typeof h.cpu === "number" ? h.cpu / (h.cpu_cores || 1) : null;
  const encParts = [ENC_NAMES[h.enc] || h.enc || "?"];
  if (typeof h.gpu === "number") encParts.push(`GPU ${hNum(h.gpu)} %`);
  if (cpuTotal != null) encParts.push(`CPU ${hNum(cpuTotal)} %`);
  const bitrate = typeof h.kbps === "number"
    ? `${Math.round(h.kbps).toLocaleString()}${h.kbps_target ? " / " + Number(h.kbps_target).toLocaleString() : ""} kb/s`
    : "–";
  const fps = typeof h.fps === "number"
    ? `${hNum(h.fps, 1)}${h.fps_target ? " / " + h.fps_target : ""}` + (typeof h.speed === "number" ? ` · ${hNum(h.speed, 2)}x` : "")
    : "–";
  const dropped = `${hNum(h.drops)} (${hNum(h.drop_rate, 1)}/s) · ${hNum(h.dups)} ${t("health_dup")}`;
  return (
    <PanelSectionRow>
      <div style={{ width: "100%", boxSizing: "border-box", padding: "8px 10px", borderRadius: 8, background: "rgba(0,0,0,0.22)" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 12, fontWeight: 800, color: "#fff" }}>
          <span>{t("health_title")}</span>
          <span style={{ color }}>{"● " + t("health_" + level)}</span>
        </div>
        {!h.has_data
          ? <div style={{ fontSize: 11, opacity: 0.7, color: "#fff", marginTop: 4 }}>{t("health_waiting")}</div>
          : <>
            {h.stale && <div style={{ fontSize: 11, color: HEALTH_COLORS.bad, marginTop: 4 }}>{t("health_stalled")}</div>}
            {row(t("health_uptime"), fmtUptime(h.uptime))}
            {row(t("health_bitrate"), bitrate)}
            {row(t("health_fps"), fps)}
            {row(t("health_dropped"), dropped, h.drop_rate > 0.1 ? HEALTH_COLORS.warn : undefined)}
            {row(t("health_encoder"), encParts.join(" · "))}
            {row(t("health_sound"), sound, soundColor)}
            {row(t("health_mic"), mic, a.mic && a.mic.attached === false && !a.mic.muted ? HEALTH_COLORS.bad : undefined)}
          </>}
      </div>
    </PanelSectionRow>
  );
}

function StreamControls({ platform, color, ready, beforeStart, clip }: {
  platform: StreamPlatform; color: string; ready: boolean;
  beforeStart?: () => Promise<void>; clip?: boolean;
}) {
  const { health } = useFeed();                           // #22 : durée sur le bouton
  const [live, setLive] = useState<string | null>(null);  // plateforme à l'antenne
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [micActive, setMicActive] = useState(false);
  const [micMuted, setMicMuted] = useState(false);
  const [stMic, setStMic] = useState(false);
  const [brb, setBrb] = useState(false);
  const [brbBusy, setBrbBusy] = useState(false);
  const [camReady, setCamReady] = useState(false);    // #24 : webcam plein écran possible
  const [camFull, setCamFull] = useState(false);
  const [camBusy, setCamBusy] = useState(false);
  const [clipBusy, setClipBusy] = useState(false);
  const [resumeLeft, setResumeLeft] = useState(0);   // > 0 : reconnexion auto en cours
  const lastClipSeen = useRef(-1);                    // -1 = pas encore lu

  // Un enregistrement local appartient à l'onglet qui l'a lancé ; on le montre
  // des deux côtés pour pouvoir l'arrêter, comme un live.
  const mine = live === platform || live === "record";
  const other = live && !mine ? live : null;
  const recOnly = live === "record";

  const apply = (r: any) => {
    // Reconnexion auto (coupure réseau…) : le live compte toujours comme le
    // nôtre, le bouton reste « Arrêter » (arrêter = abandonner la reprise).
    const p = r?.streaming ? (r?.platform || null) : (r?.resuming || null);
    setResumeLeft(!r?.streaming && r?.resuming ? (r?.resume_left || 0) : 0);
    setLive((prev) => {
      if (prev && (prev === platform || prev === "record") && !p) setMsg(t("live_stopped"));
      return p;
    });
    setMicActive(!!r?.mic); setMicMuted(!!r?.mic_muted); setBrb(!!r?.brb);
    setCamReady(!!r?.cam_full_ready); setCamFull(!!r?.cam_full);
    // #30 : clip demandé avec le raccourci manette pendant que le menu était fermé.
    const lc = r?.last_clip;
    if (clip && lc?.id && lc.id !== lastClipSeen.current) {
      if (lastClipSeen.current !== -1) {
        setMsg(lc.ok ? t("clip_created_shortcut")
          : lc.error === "missing_scope" ? t("reconnect_scopes")
          : lc.error === "not_live" ? t("clip_not_live")
          : "⚠️ " + (lc.error || t("err_clip_failed")));
      }
      lastClipSeen.current = lc.id;
    } else if (lastClipSeen.current === -1) lastClipSeen.current = lc?.id || 0;
  };

  useEffect(() => {
    call<[], any>("get_config").then((c: any) => {
      setStMic(!!streamCfg(c, platform)?.mic);
    }).catch(() => {});
    const poll = () => call<[], any>("get_stream_status").then(apply).catch(() => {});
    poll();
    const id = setInterval(poll, 2000);
    return () => clearInterval(id);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const errText = (r: any) =>
    r?.error === "busy" ? t("err_busy", { p: platformName(r?.platform) })
    : r?.error === "no_key" ? t("err_no_key")
    : r?.error === "no_yt_key" ? t("err_no_yt_key")
    : r?.error === "no_custom" ? t("err_no_custom")
    : r?.error === "yt_api" ? ytReason(r?.hint, t("err_live_failed"))
    : r?.error === "no_ffmpeg" ? "⚠️ " + (r?.hint || t("hint_no_ffmpeg"))
    : r?.error === "no_x264" ? "⚠️ " + (r?.hint || t("hint_no_x264"))
    : r?.error === "no_gst" ? "⚠️ " + (r?.hint || t("hint_no_gst"))
    : "⚠️ " + (r?.hint || r?.error || t("err_live_failed"));

  const toggleLive = async () => {
    setBusy(true); setMsg("");
    try {
      if (mine) {
        const r: any = await call("stop_stream");
        setLive(null); setLiveSource("bonecast", false);
        setMicActive(false); setMicMuted(false); setBrb(false);
        if (r?.record_path) setMsg(t("recorded_to") + r.record_path);
      } else {
        if (beforeStart) await beforeStart();
        const r: any = await call<[boolean, string], any>("start_stream", false, platform);
        if (r?.ok) { setLive(platform); setMicActive(stMic); setMicMuted(false); }
        else setMsg(errText(r));
      }
    } finally { setBusy(false); pollFeed(); }
  };

  // Enregistrement local SANS passer en live (mkv dans Vidéos/BoneCast).
  const startRecordOnly = async () => {
    setBusy(true); setMsg("");
    try {
      const r: any = await call<[boolean, string], any>("start_stream", true, platform);
      if (r?.ok) { setLive("record"); setMicActive(stMic); }
      else setMsg(r?.error === "busy" ? errText(r)
        : "⚠️ " + (r?.hint || r?.error || t("err_record_failed")));
    } finally { setBusy(false); pollFeed(); }
  };

  // BRB : écran pause à l'antenne (le live continue, micro auto-coupé).
  const toggleBrb = async () => {
    setBrbBusy(true);
    try {
      const r: any = await call(brb ? "brb_stop" : "brb_start");
      if (r?.ok) setBrb(!brb);
    } finally { setBrbBusy(false); pollFeed(); }
  };

  // #24 : webcam plein écran ↔ jeu, sans couper le live.
  const toggleCam = async () => {
    setCamBusy(true); setMsg("");
    try {
      const r: any = await call<[boolean], any>("set_webcam_full", !camFull);
      if (r?.ok) setCamFull(!!r.full); else setMsg(t("err_generic"));
    } catch { setMsg(t("err_generic")); } finally { setCamBusy(false); }
  };

  // Clip des ~30 dernières secondes (Twitch seulement, ~15 s pour le publier).
  const doClip = async () => {
    setClipBusy(true);
    try {
      const r: any = await call("create_clip");
      setMsg(r?.ok ? t("clip_created")
        : r?.error === "missing_scope" ? t("reconnect_scopes")
        : r?.error === "not_live" ? t("clip_not_live")
        : "⚠️ " + (r?.error || t("err_clip_failed")));
    } finally { setClipBusy(false); }
  };

  // Coupe/rétablit le micro sur le stream (n'affecte pas le vocal Discord).
  const toggleMicMute = async () => {
    const next = !micMuted;
    setMicMuted(next);                        // optimiste
    try {
      const r: any = await call<[boolean], any>("set_mic_mute", next);
      if (typeof r?.muted === "boolean") setMicMuted(r.muted);
      pollFeed();
    } catch { setMicMuted(!next); }           // rollback si échec
  };

  if (other) {
    return (
      <PanelSectionRow>
        <div style={{ fontSize: 12, color: "#fff", textAlign: "center", opacity: 0.85 }}>
          {t("busy_other", { p: platformName(other) })}
        </div>
      </PanelSectionRow>
    );
  }

  return (
    <>
      <PanelSectionRow>
        <ActionCard color={mine ? DANGER : color} active big
          disabled={busy || (!mine && !ready)} onClick={toggleLive}>
          {busy ? "…" : <>{mine ? <IcStop /> : <IcBroadcast />} {mine ? (recOnly ? t("stop_record") : t("stop_live")) : t("go_live")}
            {mine && health?.live && <span style={{ fontVariantNumeric: "tabular-nums", opacity: 0.9 }}>{" · " + fmtUptime(health.uptime)}</span>}</>}
        </ActionCard>
      </PanelSectionRow>
      {mine && resumeLeft > 0 && (
        <PanelSectionRow>
          <div style={{ fontSize: 12, color: "#fff", textAlign: "center", opacity: 0.85 }}>
            {t("reconnecting", { s: resumeLeft })}
          </div>
        </PanelSectionRow>
      )}
      {!live && (
        <PanelSectionRow>
          <ActionCard color={color} disabled={busy} onClick={startRecordOnly}>
            <IcRecord /> {t("record_only_btn")}
          </ActionCard>
        </PanelSectionRow>
      )}
      {mine && brb && (
        <PanelSectionRow>
          <div style={{ fontSize: 12, fontWeight: 800, color: DANGER, textAlign: "center" }}><IcPause /> {t("status_brb")}</div>
        </PanelSectionRow>
      )}
      {mine && (
        <PanelSectionRow>
          <Focusable flow-children="row" navEntryPreferPosition={NavEntryPositionPreferences.MAINTAIN_X} style={{ display: "flex", gap: 6, width: "100%" }}>
            <div style={{ flex: 1, minWidth: 0 }}>
              <ActionCard color={brb ? DANGER : color} active={brb}
                disabled={brbBusy} onClick={toggleBrb}>
                {brb ? <><IcPlay /> {t("brb_back")}</> : <><IcPause /> {t("brb_pause")}</>}
              </ActionCard>
            </div>
            {clip && !recOnly && (
              <div style={{ flex: 1, minWidth: 0 }}>
                <ActionCard color={color} disabled={clipBusy} onClick={doClip}>
                  {clipBusy ? "…" : <><IcFilm /> {t("clip_btn")}</>}
                </ActionCard>
              </div>
            )}
          </Focusable>
        </PanelSectionRow>
      )}
      {mine && camReady && (
        <PanelSectionRow>
          <ActionCard color={camFull ? DANGER : color} active={camFull} disabled={camBusy} onClick={toggleCam}>
            <IcCam /> {t(camFull ? "webcam_full_back" : "webcam_full_btn")}
          </ActionCard>
        </PanelSectionRow>
      )}
      {mine && micActive && (
        <PanelSectionRow>
          <ActionCard color={micMuted ? DANGER : color} active={micMuted} onClick={toggleMicMute}>
            {micMuted ? <><IcMicMute /> {t("mic_muted_btn")}</> : <><IcMic /> {t("mic_mute_btn")}</>}
          </ActionCard>
        </PanelSectionRow>
      )}
      {msg && <PanelSectionRow><div style={{ fontSize: 11, color: "#fff", wordBreak: "break-word" }}>{msg}</div></PanelSectionRow>}
    </>
  );
}

// Codes d'erreur bruts de l'API YouTube (champ `reason`) → phrase utile.
// Tout nouvel utilisateur tombe sur liveStreamingNotEnabled (24 h d'attente
// chez YouTube la 1re fois) : un code nu ne lui dit pas quoi faire.
const YT_REASONS: Record<string, string> = {
  liveStreamingNotEnabled: "yt_err_not_enabled",
  livePermissionBlocked: "yt_err_blocked",
  accessNotConfigured: "yt_err_api_off",
  quotaExceeded: "yt_err_quota",
  rateLimitExceeded: "yt_err_quota",
  userRequestsExceedRateLimit: "yt_err_quota",
  insufficientPermissions: "yt_err_auth",
  authError: "yt_err_auth",
  not_logged_in: "yt_err_auth",
};
const ytReason = (reason?: string, fallback?: string) => {
  const key = reason ? YT_REASONS[reason] : undefined;
  return key ? "⚠️ " + t(key) : "⚠️ YouTube : " + (reason || fallback || "");
};

const platformName = (p?: string) =>
  p === "youtube" ? "YouTube" : p === "custom" ? t("custom_name")
  : p === "record" ? t("recording_name") : "Twitch";

type StreamPlatform = "twitch" | "youtube" | "custom";
// Réglages de qualité propres à chaque plateforme (rien n'est partagé).
const streamCfg = (c: any, p: StreamPlatform) =>
  p === "youtube" ? c?.youtube?.stream : p === "custom" ? c?.custom?.stream : c?.stream;

// ── Onglet RTMP PERSONNALISÉ : serveur + clé fournis par le service (#4) ─────
// TikTok, Kick, Facebook… donnent une adresse de serveur et une clé de stream.
// L'adresse est affichée ; la clé, jamais (seulement « enregistrée »).
function CustomSection({ onChange }: { onChange: () => void }) {
  const [cu, setCu] = useState<any>({});
  const [urlInput, setUrlInput] = useState("");
  const [keyInput, setKeyInput] = useState("");
  const [msg, setMsg] = useState("");
  const refresh = () =>
    call<[], any>("get_config").then((c: any) => {
      const v = c?.custom || {};
      setCu(v); setUrlInput((prev) => prev || v.url || "");
    }).catch(() => {});
  useEffect(() => { refresh(); }, []);
  const save = async (patch: any) => {
    setMsg("");
    const r: any = await call<[any], any>("custom_set_settings", patch).catch(() => null);
    if (!r?.ok) setMsg(r?.error === "bad_url" ? t("err_bad_url")
      : r?.error === "bad_key" ? t("err_bad_key") : t("err_generic"));
    else setMsg(t("custom_saved"));
    refresh(); onChange();
  };
  return (
    <>
      <PanelSectionRow>
        <div style={{ fontSize: 11, opacity: 0.75, color: "#fff" }}>
          <IcKey /> {t("custom_intro")}
        </div>
      </PanelSectionRow>
      <PanelSectionRow>
        <TextField label={t("custom_url_label")} value={urlInput}
          placeholder="rtmp://…"
          onChange={(e: any) => setUrlInput(e?.target?.value ?? "")} />
      </PanelSectionRow>
      <PanelSectionRow>
        <TextField label={t("custom_key_label")} value={keyInput} bIsPassword
          placeholder={cu.key_set ? t("yt_key_saved") : ""}
          onChange={(e: any) => setKeyInput(e?.target?.value ?? "")} />
      </PanelSectionRow>
      <PanelSectionRow>
        <Focusable flow-children="row" navEntryPreferPosition={NavEntryPositionPreferences.MAINTAIN_X} style={{ display: "flex", gap: 6, width: "100%" }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <ActionCard color={CUSTOM} disabled={!urlInput.trim() && !keyInput.trim()}
              onClick={() => {
                const patch: any = { url: urlInput };
                if (keyInput.trim()) patch.key = keyInput;
                save(patch); setKeyInput("");
              }}>
              <IcSave /> {t("custom_save")}
            </ActionCard>
          </div>
          {(cu.url || cu.key_set) && (
            <div style={{ flex: 1, minWidth: 0 }}>
              <ActionCard color={DANGER} onClick={() => { setUrlInput(""); save({ url: "", key: "" }); }}>
                {t("custom_clear")}
              </ActionCard>
            </div>
          )}
        </Focusable>
      </PanelSectionRow>
      <PanelSectionRow>
        <div style={{ fontSize: 10, opacity: 0.6, color: "#fff" }}>{t("custom_help")}</div>
      </PanelSectionRow>
      {msg && <PanelSectionRow><div style={{ fontSize: 11, color: "#fff" }}>{msg}</div></PanelSectionRow>}
    </>
  );
}

// ── Onglet YOUTUBE : connexion Google (ou clé manuelle) + titre + live ──────
function YouTubeSection({ onChange }: { onChange: () => void }) {
  const [yt, setYt] = useState<any>({});
  const [keyInput, setKeyInput] = useState("");
  const [authing, setAuthing] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);
  const [authCode, setAuthCode] = useState("");
  const [authUrl, setAuthUrl] = useState("");
  const [msg, setMsg] = useState("");

  const refresh = () =>
    call<[], any>("get_config").then((c: any) => setYt(c?.youtube || {})).catch(() => {});
  useEffect(() => { refresh(); }, []);

  // Poll tant qu'on attend l'autorisation Google (device flow).
  useEffect(() => {
    if (!authing) return;
    const id = setInterval(async () => {
      try {
        const r: any = await call("yt_auth_poll");
        if (r?.status === "ok") {
          setAuthing(false); setAuthCode(""); setMsg(t("auth_connected")); refresh(); onChange();
        } else if (["expired", "denied", "error"].includes(r?.status)) {
          setAuthing(false); setAuthCode("");
          setMsg(r.status === "expired" ? t("auth_expired")
               : r.status === "denied" ? t("auth_denied") : t("auth_error"));
        }
      } catch { /* on continue à poller */ }
    }, 5000);
    return () => clearInterval(id);
  }, [authing]); // eslint-disable-line react-hooks/exhaustive-deps

  const startAuth = async () => {
    setAuthBusy(true); setMsg("");
    try {
      const r: any = await call("yt_auth_start");
      if (r?.ok) {
        setAuthCode(r.user_code || "");
        setAuthUrl((r.verification_uri || "google.com/device").replace(/^https?:\/\/(www\.)?/, ""));
        setAuthing(true);
      } else setMsg("⚠️ " + (r?.error || t("err_generic")));
    } finally { setAuthBusy(false); }
  };
  const save = (patch: any) =>
    call<[any], any>("yt_set_settings", patch).then(() => { refresh(); onChange(); }).catch(() => {});

  const loggedIn = !!yt.logged_in;

  return (
    <>
      {loggedIn ? (
        <PanelSectionRow>
          <div style={{ fontSize: 13, color: YOUTUBE, fontWeight: 700 }}>
            <FaYoutube style={{ verticalAlign: "-0.125em" }} /> {yt.channel || t("connected")}
          </div>
        </PanelSectionRow>
      ) : yt.login_available && (
        <>
          <PanelSectionRow>
            <ActionCard color={YOUTUBE} active disabled={authBusy || authing} onClick={startAuth}>
              <FaYoutube style={{ verticalAlign: "-0.125em" }} /> {authing ? t("login_waiting") : authBusy ? "…" : t("yt_login_button")}
            </ActionCard>
          </PanelSectionRow>
          {authCode && (
            <PanelSectionRow>
              <div style={{ fontSize: 12, color: "#fff", lineHeight: 1.6, border: `1px solid ${YOUTUBE}`, borderRadius: 8, padding: 10, textAlign: "center" }}>
                {t("go_to")} <span style={{ color: YOUTUBE, fontWeight: 700 }}>{authUrl}</span> {t("and_enter")}
                <div style={{ fontSize: 22, fontWeight: 800, letterSpacing: 4, marginTop: 4 }}>{authCode}</div>
              </div>
            </PanelSectionRow>
          )}
        </>
      )}
      {loggedIn && (
        <>
          <TitleEditor placeholder={yt.title || t("title_placeholder")} color={YOUTUBE}
            onSave={(value) => save({ title: value })} />
          <PanelSectionRow>
            <DropdownItem label={t("yt_privacy")} selectedOption={yt.privacy || "public"}
              rgOptions={[
                { data: "public", label: t("yt_public") },
                { data: "unlisted", label: t("yt_unlisted") },
                { data: "private", label: t("yt_private") },
              ]} onChange={(e: any) => save({ privacy: e.data })} />
          </PanelSectionRow>
          {/* Latence du live (#1) : prise en compte au prochain lancement. */}
          <PanelSectionRow>
            <DropdownItem label={t("yt_latency")} selectedOption={yt.latency || "normal"}
              rgOptions={[
                { data: "normal", label: t("yt_latency_normal") },
                { data: "low", label: t("yt_latency_low") },
                { data: "ultraLow", label: t("yt_latency_ultra") },
              ]} onChange={(e: any) => save({ latency: e.data })} />
          </PanelSectionRow>
          <PanelSectionRow>
            <div style={{ fontSize: 11, opacity: 0.75, color: "#fff" }}>
              <IcController /> {t("yt_category_note")}
            </div>
          </PanelSectionRow>
        </>
      )}
      {!loggedIn && (
        <>
          <PanelSectionRow>
            <div style={{ fontSize: 11, opacity: 0.75, color: "#fff" }}>
              <IcKey /> {yt.login_available ? t("yt_or_key") : t("yt_key_intro")}
            </div>
          </PanelSectionRow>
          <PanelSectionRow>
            <TextField label={t("yt_key_label")} value={keyInput} bIsPassword
              placeholder={yt.key_set ? t("yt_key_saved") : ""}
              onChange={(e: any) => setKeyInput(e?.target?.value ?? "")} />
          </PanelSectionRow>
          <PanelSectionRow>
            <Focusable flow-children="row" navEntryPreferPosition={NavEntryPositionPreferences.MAINTAIN_X} style={{ display: "flex", gap: 6, width: "100%" }}>
              <div style={{ flex: 1, minWidth: 0 }}>
                <ActionCard color={YOUTUBE} disabled={!keyInput.trim()}
                  onClick={() => { save({ key: keyInput }); setKeyInput(""); }}>
                  <IcSave /> {t("yt_key_save")}
                </ActionCard>
              </div>
              {yt.key_set && (
                <div style={{ flex: 1, minWidth: 0 }}>
                  <ActionCard color={DANGER} onClick={() => save({ key: "" })}>
                    {t("yt_key_clear")}
                  </ActionCard>
                </div>
              )}
            </Focusable>
          </PanelSectionRow>
          <PanelSectionRow>
            <div style={{ fontSize: 10, opacity: 0.6, color: "#fff" }}>{t("yt_key_help")}</div>
          </PanelSectionRow>
        </>
      )}
      {msg && <PanelSectionRow><div style={{ fontSize: 11, color: "#fff" }}>{msg}</div></PanelSectionRow>}
    </>
  );
}

// ── Onglet LIVE (#32) : plateforme, boutons, santé, réglages repliés ─────────
const HEALTH_SHOWN_KEY = "bonecast_health_shown";
function LiveTab() {
  const [{ platform }, pick] = useSelection();
  const { status } = useFeed();
  const [cfg, setCfg] = useState<any>(null);
  const [open, setOpen] = useState(false);
  const [showHealth, setShowHealth] = useState(() => {
    try { return localStorage.getItem(HEALTH_SHOWN_KEY) !== "0"; } catch { return true; }
  });
  const refresh = () => call<[], any>("get_config").then((c: any) => setCfg(c || {})).catch(() => {});
  useEffect(() => {
    refresh();
    call<[], any>("twitch_session").then((r: any) => { if (r?.expired) refresh(); }).catch(() => {});
  }, []);

  // Un live (ou sa reconnexion) tourne ailleurs : on montre SA plateforme, sinon
  // la liste verrouillée resterait sur une autre et cacherait « Arrêter ».
  const active = activePlatform(status);
  useEffect(() => {
    if (active && active !== "record" && active !== platform)
      pick({ platform: active as StreamPlatform, tab: "live" });
  }, [active, platform]); // eslint-disable-line react-hooks/exhaustive-deps

  const ready = platform === "twitch" ? !!cfg?.key_set
    : platform === "youtube" ? !!(cfg?.youtube?.logged_in || cfg?.youtube?.key_set)
    : !!cfg?.custom?.url;
  // Pas encore connecté : les réglages s'ouvrent seuls, pour qu'on voie quoi faire.
  useEffect(() => { setOpen(!!cfg && !ready); }, [platform, !cfg]); // eslint-disable-line react-hooks/exhaustive-deps
  const expired = platform === "twitch" && !!cfg?.session_expired;      // session à refaire : pareil
  useEffect(() => { if (expired) setOpen(true); }, [expired]);

  const color = platform === "youtube" ? YOUTUBE : platform === "custom" ? CUSTOM : TWITCH;
  const beforeStart = async () => {
    // Catégorie Twitch auto = jeu en cours (Steam OU raccourci non-Steam).
    try {
      const gn = (Router as any)?.MainRunningApp?.display_name;
      if (gn) await call<[string], any>("set_game", gn);
    } catch { /* pas de jeu détecté → on garde la catégorie précédente */ }
  };
  return (
    <>
      <PanelSection title={t("tab_live")} icon={<IcBroadcast />}>
        <PanelSectionRow>
          <DropdownItem label={t("live_platform")} selectedOption={platform} disabled={!!active}
            rgOptions={[
              { data: "twitch", label: <><FaTwitch style={{ verticalAlign: "-0.125em" }} /> Twitch</> },
              { data: "youtube", label: <><FaYoutube style={{ verticalAlign: "-0.125em" }} /> YouTube</> },
              { data: "custom", label: <><IcBroadcast /> RTMP</> },
            ]} onChange={(e: any) => pick({ platform: e.data, tab: "live" })} />
        </PanelSectionRow>
        <StreamControls key={platform} platform={platform as StreamPlatform} color={color} ready={ready}
          clip={platform === "twitch"} beforeStart={platform === "twitch" ? beforeStart : undefined} />
      </PanelSection>
      <PanelSection title={t("health_title")} icon={<IcHealth />}>
        <PanelSectionRow>
          <ToggleField label={t("health_show")} description={t("health_show_desc")} checked={showHealth}
            onChange={(v: boolean) => {
              setShowHealth(v);
              try { localStorage.setItem(HEALTH_SHOWN_KEY, v ? "1" : "0"); } catch {}
            }} />
        </PanelSectionRow>
        {showHealth && <HealthPanel />}
      </PanelSection>
      <Fold title={t("platform_settings", { p: platform === "custom" ? "RTMP" : platformName(platform) })}
        icon={platform === "twitch" ? <FaTwitch /> : platform === "youtube" ? <FaYoutube /> : <IcBroadcast />}
        open={open} onToggle={setOpen}>
        {platform === "twitch" ? <TwitchSection onChange={refresh} />
          : platform === "custom" ? <CustomSection onChange={refresh} /> : <YouTubeSection onChange={refresh} />}
      </Fold>
      <WebcamQuick />
    </>
  );
}

// ── Onglet CHAT : une liste pour choisir le chat, puis ses réglages (#32) ────
const CHAT_PLATFORM_KEY = "bonecast_chat_platform";
type ChatPlatform = "twitch" | "youtube";
function ChatTab() {
  const [platform, setPlatform] = useState<ChatPlatform>(() => {
    let v: string | null = null;
    try { v = localStorage.getItem(CHAT_PLATFORM_KEY); } catch {}
    return (v || lastStreamPlatform()) === "youtube" ? "youtube" : "twitch";
  });
  return (
    <>
      <PanelSection title={t("chat_platform")} icon={<IcChat />}>
        <PanelSectionRow>
          <DropdownItem label={t("live_platform")} selectedOption={platform}
            rgOptions={[
              { data: "twitch", label: <><FaTwitch style={{ verticalAlign: "-0.125em" }} /> Twitch</> },
              { data: "youtube", label: <><FaYoutube style={{ verticalAlign: "-0.125em" }} /> YouTube</> },
            ]}
            onChange={(e: any) => {
              setPlatform(e.data);
              try { localStorage.setItem(CHAT_PLATFORM_KEY, e.data); } catch {}
            }} />
        </PanelSectionRow>
      </PanelSection>
      <ChatSection key={platform} platform={platform} />
      <TtsSection />
    </>
  );
}

// #37 : lecture du chat à voix haute. Deux choix séparés, désactivés au départ :
// l'entendre soi-même, et la faire entendre aussi aux spectateurs.
const VOICES: [string, string][] = [["en", "English"], ["fr", "Français"], ["de", "Deutsch"], ["es", "Español"],
  ["it", "Italiano"], ["pt", "Português"], ["nl", "Nederlands"], ["pl", "Polski"], ["ru", "Русский"],
  ["zh-CN", "中文"], ["ja", "日本語"], ["ko", "한국어"]];
function useTts(): [any, (patch: any) => void] {
  const [v, setV] = useState<any>(null);
  useEffect(() => { call<[], any>("get_config").then((c: any) => setV(c?.tts || null)).catch(() => {}); }, []);
  const push = (patch: any) => {
    setV((prev: any) => ({ ...prev, ...patch }));
    call<[any], any>("set_tts", patch).then((r: any) => {
      // Seulement l'état : une réponse en retard ne doit pas ramener un curseur en arrière.
      if (r?.tts) setV((prev: any) => ({ ...prev, ready: r.tts.ready, blocked: r.tts.blocked, voices: r.tts.voices, live: r.tts.live }));
    }).catch(() => {});
  };
  return [v, push];
}
const TtsStream = ({ v, push }: { v: any; push: (patch: any) => void }) => (
  <PanelSectionRow>
    <ToggleField label={t("tts_stream")} description={t("tts_stream_desc")} checked={!!v.stream}
      onChange={(on: boolean) => push({ stream: on })} bottomSeparator="none" />
  </PanelSectionRow>
);
function TtsSoundRow() {
  const [v, push] = useTts();
  return v?.on ? <TtsStream v={v} push={push} /> : null;
}
// Voix naturelle : facultative, téléchargée seulement quand on le demande. La voix
// légère du système reste celle de départ, et prend le relais en cas de souci.
function TtsNatural({ v, push }: { v: any; push: (patch: any) => void }) {
  const [dl, setDl] = useState<any>(v.dl);
  const [err, setErr] = useState("");
  const [voices, setVoices] = useState<any[]>(v.voices || []);
  const [pick, setPick] = useState<string>(v.natural || "");
  useEffect(() => setVoices(v.voices || []), [v.voices]);
  const refresh = () => call<[], any>("get_tts").then((r: any) => {
    setDl(r?.dl || null);
    setVoices(r?.voices || []);
  }).catch(() => {});
  useEffect(() => {
    if (!dl) return;
    const id = setInterval(refresh, 1000);
    return () => clearInterval(id);
  }, [!!dl]);
  if (!voices.length) return null;
  const voice = voices.find((x: any) => x.id === pick);
  const choose = (id: string) => {
    setPick(id);
    setErr("");
    if (!id || voices.find((x: any) => x.id === id)?.installed) push({ natural: id });
  };
  const run = async (method: string) => {
    setErr("");
    if (method === "download_tts_voice") setDl({ id: pick, pct: 0 });
    const r: any = await call<[string], any>(method, pick).catch(() => null);
    if (!r?.ok) setErr(t(r?.error === "live" ? "tts_dl_live" : "tts_dl_fail"));
    else if (method === "remove_tts_voice") setPick("");
    refresh();
  };
  return (
    <>
      <PanelSectionRow>
        <DropdownItem label={t("tts_engine")} selectedOption={voice ? pick : ""} disabled={!!dl}
          rgOptions={[{ data: "", label: t("tts_light") },
            ...voices.map((x: any) => ({ data: x.id, label: t("tts_natural", { v: x.name }) }))]}
          onChange={(e: any) => choose(e.data)} />
      </PanelSectionRow>
      {voice && (
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.65, lineHeight: 1.35 }}>{t("tts_natural_desc")}</div>
        </PanelSectionRow>
      )}
      {voice && (
        <PanelSectionRow>
          {voice.installed && !dl
            ? <ActionCard onClick={() => run("remove_tts_voice")}>{t("tts_rm")}</ActionCard>
            : <ActionCard disabled={!!dl || v.live} onClick={() => run("download_tts_voice")}>
                {dl ? t("tts_dl_run", { v: dl.pct }) : t("tts_dl", { v: voice.mb })}
              </ActionCard>}
        </PanelSectionRow>
      )}
      {voice && (err || (v.live && !voice.installed)) && (
        <PanelSectionRow>
          <div style={{ fontSize: 11, color: "#ffcc8a", lineHeight: 1.35 }}>{err || t("tts_dl_live")}</div>
        </PanelSectionRow>
      )}
    </>
  );
}

function TtsSection() {
  const [v, push] = useTts();
  const [msg, setMsg] = useState("");
  if (!v) return null;
  const test = async () => {
    setMsg("");
    const r: any = await call<[string], any>("test_tts", t("tts_sample")).catch(() => null);
    if (!r?.ok) setMsg(t(r?.error === "no_engine" ? "tts_no_engine" : r?.error === "blocked" ? "tts_next_live" : "err_generic"));
  };
  const slider = (key: string, min: number, max: number, step: number) => (
    <PanelSectionRow>
      <SliderField label={t("tts_" + key, { v: v[key] })} value={v[key]} min={min} max={max} step={step}
        showValue={false} onChange={(n: number) => push({ [key]: n })} bottomSeparator="none" />
    </PanelSectionRow>
  );
  const warning = !v.ready ? t("tts_no_engine") : v.on && v.blocked ? t("tts_next_live") : msg;
  return (
    <PanelSection title={t("tts_title")} icon={<IcSound />}>
      <PanelSectionRow>
        <ToggleField label={t("tts_on")} description={t("tts_on_desc")} checked={!!v.on} disabled={!v.ready && !v.on}
          onChange={(on: boolean) => push({ on })} bottomSeparator="none" />
      </PanelSectionRow>
      {warning && <PanelSectionRow><div style={{ fontSize: 11, color: "#ffcc8a", lineHeight: 1.35 }}>{warning}</div></PanelSectionRow>}
      {!!v.on && (
        <>
          <TtsStream v={v} push={push} />
          <PanelSectionRow>
            <ToggleField label={t("tts_names")} checked={!!v.names}
              onChange={(names: boolean) => push({ names })} bottomSeparator="none" />
          </PanelSectionRow>
          {slider("gap", 1, 30, 1)}
          <PanelSectionRow>
            <div style={{ fontSize: 11, opacity: 0.65, lineHeight: 1.35 }}>{t("tts_spam")}</div>
          </PanelSectionRow>
          {slider("volume", 10, 100, 5)}
          {slider("speed", 60, 160, 10)}
          <PanelSectionRow>
            <DropdownItem label={t("tts_voice")} selectedOption={v.voice}
              rgOptions={[{ data: "auto", label: t("tts_voice_auto") }, ...VOICES.map(([data, label]) => ({ data, label }))]}
              onChange={(e: any) => push({ voice: e.data })} />
          </PanelSectionRow>
          <TtsNatural key={v.voice} v={v} push={push} />
          <PanelSectionRow>
            <ActionCard disabled={!v.ready} onClick={test}><IcSound /> {t("tts_test")}</ActionCard>
          </PanelSectionRow>
        </>
      )}
    </PanelSection>
  );
}

// Chat d'une plateforme : overlay + écrire dans son chat.
function ChatSection({ platform }: { platform: "twitch" | "youtube" }) {
  const yt = platform === "youtube";
  // Connecté à Twitch sans le droit de lire les followers (login antérieur) →
  // l'overlay ne peut pas afficher les nouveaux follows : on le dit.
  const [followsMissing, setFollowsMissing] = useState(false);
  useEffect(() => {
    if (yt) return;
    call<[], any>("get_config")
      .then((c: any) => setFollowsMissing(!!c?.logged_in && c?.follows_scope === false))
      .catch(() => {});
  }, [yt]);
  const color = yt ? YOUTUBE : TWITCH;
  const [canSend, setCanSend] = useState(!yt);
  const [otherOverlay, setOtherOverlay] = useState<string | null>(null);
  const [channelInput, setChannelInput] = useState("");
  const [channelSet, setChannelSet] = useState("");
  const [overlayOn, setOverlayOn] = useState(false);
  const [ov, setOv] = useState<any>({ opacity: 62, fontSize: 13, width: 360, height: 460, pos: "tl", badges: true, thirdParty: true });
  const [chatInput, setChatInput] = useState("");
  const [chatMsg, setChatMsg] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [scOverlay, setScOverlay] = useState(false);   // #20 : overlay Steamcord ouvert

  const refresh = () =>
    call<[], any>("get_config").then((c: any) => {
      const src = yt ? c?.youtube : c;
      setChannelSet((yt ? src?.chat_source : src?.channel) || "");
      setOverlayOn(!!src?.overlay_on);
      if (src?.overlay) setOv((p: any) => ({ ...p, ...src.overlay }));
      if (yt) setCanSend(!!src?.can_send);
      const pf = c?.overlay_platform;
      setOtherOverlay(pf && pf !== platform ? pf : null);
      setScOverlay(!!c?.steamcord_overlay);
    }).catch(() => {});
  useEffect(() => { refresh(); }, []);

  const pushOv = (patch: any) =>
    setOv((prev: any) => { const next = { ...prev, ...patch }; call("set_overlay_settings", next, platform).catch(() => {}); return next; });
  const toggleOverlay = async (v: boolean) => {
    setOverlayOn(v); setChatMsg("");
    try {
      const r: any = v ? await call<[string], any>("start_overlay", platform) : await call("stop_overlay");
      if (r?.error === "busy") setChatMsg(t("overlay_busy", { p: platformName(r?.platform) }));
      else if (v && r?.error === "overlay_stopped") setOverlayOn(false);   // closed while starting (#29)
      else if (v && r?.ok === false) {
        // L'overlay n'a pas pu démarrer : le dire au lieu d'afficher « activé »
        // sans rien à l'écran (BoneCast #5).
        setOverlayOn(false);
        setChatMsg(r?.error === "missing_deps" ? (r?.hint || t("overlay_failed"))
          : r?.error === "no_channel" ? t("overlay_no_channel") : t("overlay_failed"));
      }
    } catch { /* noop */ }
    refresh();
  };

  // Message dans SON chat Twitch (Helix — nécessite le scope user:write:chat).
  const sendChat = async () => {
    if (!chatInput.trim()) return;
    setChatBusy(true); setChatMsg("");
    try {
      const r: any = await call<[string], any>(yt ? "yt_send_chat" : "send_chat", chatInput);
      if (r?.ok) { setChatInput(""); setChatMsg(t("sent")); }
      else setChatMsg(r?.error === "missing_scope"
        ? t("reconnect_scopes")
        : r?.error === "not_live" ? t("yt_chat_not_live")
        : yt && r?.error && r.error !== "empty" ? ytReason(r.error)
        : "⚠️ " + (r?.error || t("err_send_failed")));
    } finally { setChatBusy(false); }
  };

  return (
    <>
      {canSend && <PanelSection title={t("chat_write_title")} icon={<IcSend />}>
      {followsMissing && (
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.75, color: "#fff", lineHeight: 1.5 }}>
            {t("follows_reconnect")}
          </div>
        </PanelSectionRow>
      )}
        <PanelSectionRow>
          <TextField label={t("message_label")} value={chatInput}
            placeholder={t("chat_placeholder")}
            onChange={(e: any) => setChatInput(e?.target?.value ?? "")} />
        </PanelSectionRow>
        <PanelSectionRow>
          <ActionCard color={color} disabled={chatBusy || !chatInput.trim()} onClick={sendChat}>
            {chatBusy ? "…" : <><IcSend /> {t("send")}</>}
          </ActionCard>
        </PanelSectionRow>
        {chatMsg && <PanelSectionRow><div style={{ fontSize: 11, color: "#fff" }}>{chatMsg}</div></PanelSectionRow>}
      </PanelSection>}
      <PanelSection title={t("overlay_title")} icon={<IcChat />}>
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.75, color: "#fff" }}>
            {yt ? (channelSet ? t("yt_channel_current", { ch: channelSet }) : t("yt_channel_none"))
              : channelSet ? t("channel_current", { ch: channelSet }) : t("channel_none")}
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <TextField label={t("channel_other_label")} value={channelInput}
            placeholder={channelSet || (yt ? t("yt_channel_placeholder") : t("channel_placeholder"))}
            onChange={(e: any) => setChannelInput(e?.target?.value ?? "")} />
        </PanelSectionRow>
        <PanelSectionRow>
          <ActionCard color={color} disabled={!channelInput}
            onClick={() => (yt ? call<[any], any>("yt_set_settings", { chat_channel: channelInput })
              : call<[string], any>("set_channel", channelInput))
              .then(() => { setChannelInput(""); refresh(); }).catch(() => {})}>
            <IcSave /> {t("channel_use")}
          </ActionCard>
        </PanelSectionRow>
        {otherOverlay && (
          <PanelSectionRow>
            <div style={{ fontSize: 11, color: "#ffcc8a" }}>
              {t("overlay_busy", { p: platformName(otherOverlay) })}
            </div>
          </PanelSectionRow>
        )}
        {scOverlay && (
          <PanelSectionRow>
            <div style={{ fontSize: 11, color: "#ffcc8a", lineHeight: 1.35 }}>
              {t("overlay_steamcord_conflict")}
            </div>
          </PanelSectionRow>
        )}
        {!canSend && chatMsg && <PanelSectionRow><div style={{ fontSize: 11, color: "#fff" }}>{chatMsg}</div></PanelSectionRow>}
        <PanelSectionRow>
          <ToggleField label={t("overlay_show")}
            description={!channelSet ? t("overlay_need_channel") : ov.withLive ? t("overlay_live_managed") : t("overlay_desc")}
            checked={overlayOn} onChange={toggleOverlay}
            disabled={!channelSet || !!otherOverlay || !!ov.withLive} bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField label={t("overlay_with_live")} description={t("overlay_with_live_desc")}
            checked={!!ov.withLive} onChange={(v: boolean) => pushOv({ withLive: v })}
            disabled={!channelSet} bottomSeparator="none" />
        </PanelSectionRow>
        {(overlayOn || !!ov.withLive) && (
          <>
            <PanelSectionRow>
              <SliderField label={t("opacity", { v: ov.opacity })} value={ov.opacity}
                min={0} max={95} step={5} showValue={false}
                onChange={(v: number) => pushOv({ opacity: v })} bottomSeparator="none" />
            </PanelSectionRow>
            <PanelSectionRow>
              <SliderField label={t("font_size", { v: ov.fontSize })} value={ov.fontSize}
                min={10} max={22} step={1} showValue={false}
                onChange={(v: number) => pushOv({ fontSize: v })} bottomSeparator="none" />
            </PanelSectionRow>
            <PanelSectionRow>
              <SliderField label={t("width", { v: ov.width })} value={ov.width}
                min={240} max={640} step={10} showValue={false}
                onChange={(v: number) => pushOv({ width: v })} bottomSeparator="none" />
            </PanelSectionRow>
            <PanelSectionRow>
              <SliderField label={t("height", { v: ov.height })} value={ov.height}
                min={200} max={900} step={20} showValue={false}
                onChange={(v: number) => pushOv({ height: v })} bottomSeparator="none" />
            </PanelSectionRow>
            <PanelSectionRow>
              <DropdownItem label={t("position")} rgOptions={[
                { data: "tl", label: t("pos_tl") }, { data: "tr", label: t("pos_tr") },
                { data: "bl", label: t("pos_bl") }, { data: "br", label: t("pos_br") },
                { data: "left", label: t("pos_left") }, { data: "right", label: t("pos_right") },
              ]} selectedOption={ov.pos} onChange={(e: any) => pushOv({ pos: e.data })} />
            </PanelSectionRow>
            <PanelSectionRow>
              <SliderField label={ov.outline ? t("overlay_outline", { v: ov.outline }) : t("overlay_outline_off")} value={ov.outline || 0}
                min={0} max={4} step={1} showValue={false}
                onChange={(v: number) => pushOv({ outline: v })} bottomSeparator="none" />
            </PanelSectionRow>
            <PanelSectionRow>
              <ToggleField label={t("overlay_border")} checked={ov.border !== false}
                onChange={(v: boolean) => pushOv({ border: v })} bottomSeparator="none" />
            </PanelSectionRow>
            {!yt && <PanelSectionRow>
              <ToggleField label={t("show_badges")} checked={!!ov.badges}
                onChange={(v: boolean) => pushOv({ badges: v })} bottomSeparator="none" />
            </PanelSectionRow>}
            {!yt && <PanelSectionRow>
              <ToggleField label={t("third_party_emotes")} checked={!!ov.thirdParty}
                onChange={(v: boolean) => pushOv({ thirdParty: v })} bottomSeparator="none" />
            </PanelSectionRow>}
          </>
        )}
      </PanelSection>
    </>
  );
}

// ── Onglet CONFIG : réglages stream + mises à jour + à propos + déconnexion ──
function RecordLocation() {
  const [loc, setLoc] = useState<any>(null);
  const load = () => call<[], any>("get_record_locations").then(setLoc).catch(() => {});
  useEffect(() => { load(); }, []);
  if (!loc?.options) return null;
  const label = (o: any) => {
    const where = o.internal ? t("record_internal") : o.name;
    return o.free_gb != null ? `${where} — ${t("record_free", { gb: o.free_gb })}` : where;
  };
  return (
    <>
      <PanelSectionRow>
        <DropdownItem label={t("record_location")} selectedOption={loc.selected}
          description={loc.missing ? t("record_missing", { d: loc.missing }) : t("record_location_desc")}
          rgOptions={loc.options.map((o: any) => ({ data: o.id, label: label(o) }))}
          onChange={(e: any) => call<[string], any>("set_record_drive", e.data).then(load).catch(() => {})} />
      </PanelSectionRow>
    </>
  );
}

// Délai pendant lequel un live coupé (réseau, Arrêter par erreur, redémarrage)
// peut reprendre au même endroit. Réglage commun aux deux plateformes.
function ResumeWindow() {
  const [sec, setSec] = useState<number | null>(null);
  useEffect(() => {
    call<[], any>("get_resume_window").then((r: any) => setSec(r?.seconds ?? 15)).catch(() => {});
  }, []);
  if (sec === null) return null;
  return (
    <PanelSectionRow>
      <DropdownItem label={t("resume_window")} selectedOption={sec}
        description={t("resume_desc")}
        rgOptions={[
          { data: 0, label: t("resume_off") },
          ...[15, 30, 60, 120].map((v) => ({ data: v, label: v < 60 ? `${v} s` : `${v / 60} min` })),
        ]}
        onChange={(e: any) => call<[number], any>("set_resume_window", e.data)
          .then((r: any) => r?.ok && setSec(r.seconds)).catch(() => {})} />
    </PanelSectionRow>
  );
}

// #33 (th3tricster) : on parle 4 secondes, puis on s'entend comme dans le live.
function MicTest({ disabled }: { disabled?: boolean }) {
  const [step, setStep] = useState<"" | "rec" | "play">("");
  const [msg, setMsg] = useState("");
  const run = async () => {
    setMsg(""); setStep("rec");
    try {
      const r: any = await call<[], any>("mic_test_record");
      if (!r?.ok) {
        setMsg(t(r?.error === "live" ? "mic_test_live" : r?.error === "no_mic" ? "mic_none"
          : r?.error === "no_sound" ? "mic_test_none" : "err_generic"));
        return;
      }
      setMsg(`${r.device}\n${t("mic_test_" + r.verdict, { v: Math.round(r.level_db) })}`);
      if (r.verdict !== "none") { setStep("play"); await call<[], any>("mic_test_play"); }
    } catch { setMsg(t("err_generic")); } finally { setStep(""); }
  };
  return (
    <PanelSectionRow>
      <ActionCard color={step === "rec" ? DANGER : TWITCH} active={step === "rec"} disabled={disabled || !!step} onClick={run}>
        <IcMic /> {t(step === "rec" ? "mic_test_rec" : step === "play" ? "mic_test_play" : "mic_test")}
      </ActionCard>
      <div role="status" style={{ fontSize: 11, color: MUTED, lineHeight: 1.35, marginTop: 5, whiteSpace: "pre-line", overflowWrap: "anywhere" }}>
        {msg || t("mic_test_desc")}
      </div>
    </PanelSectionRow>
  );
}

// Écran plus haut que le 16:9 (Deck, Legion Go…) : le seul cas où le rognage a un
// sens. La taille vient de la fenêtre du menu, celle du contexte partagé vaut
// 1×1. Taille illisible = null : on montre l'option plutôt que de la perdre.
const tallerThan16by9 = (w: number, h: number): boolean | null =>
  w > 100 && h > 100 ? w * 900 < h * 16 * 99 : null;

function StreamSettings({ platform }: { platform: StreamPlatform }) {
  const [tall, setTall] = useState<boolean | null>(false);
  const screenProbe = useCallback((el: HTMLDivElement | null) => {
    const s = el?.ownerDocument?.defaultView?.screen;
    if (el) setTall(tallerThan16by9(s?.width ?? 0, s?.height ?? 0));
  }, []);
  const [encoders, setEncoders] = useState<string[]>(["software"]);
  const [steamcord, setSteamcord] = useState(false);
  const [audio, setAudio] = useState<any>(null);       // micros et sorties branchés
  const [st, setSt] = useState<any>({ resolution: "720p", fps: 30, bitrate: 4500,
    audio_bitrate: 160, keyframe: 2, encoder: "auto", mic: false, record: false,
    vol_game: 100, vol_mic: 100, vol_discord: 100, mic_denoise: "off", mic_device: "", game_device: "" });

  useEffect(() => {
    call<[], any>("get_config").then((c: any) => {
      const cur = streamCfg(c, platform);
      if (cur) setSt((p: any) => ({ ...p, ...cur }));
      setSteamcord(!!c?.steamcord);
    }).catch(() => {});
    call<[], any>("get_encoders").then((e: any) => {
      if (Array.isArray(e?.available)) setEncoders(e.available);
    }).catch(() => {});
    const devices = () => call<[], any>("get_audio_devices").then(setAudio).catch(() => {});
    devices();
    const id = setInterval(devices, 5000);              // un micro se branche à tout moment
    return () => clearInterval(id);
  }, []);
  // Un appareil choisi puis débranché reste visible : le live prend l'automatique.
  const deviceOptions = (list: any[] = [], auto: string | undefined, chosen: string) => [
    { data: "", label: t("device_auto") + (auto ? ` (${auto})` : "") },
    ...list.map((d: any) => ({ data: d.id, label: d.name })),
    ...(chosen && !list.some((d: any) => d.id === chosen)
      ? [{ data: chosen, label: `${chosen} (${t("device_missing")})` }] : []),
  ];

  // Applique un réglage et le persiste côté backend (par compte).
  const pushSt = (patch: any) =>
    setSt((prev: any) => { const next = { ...prev, ...patch };
      call("set_stream_settings", next, platform).catch(() => {}); return next; });

  const software = st.encoder === "software" || (st.encoder === "auto"
    && !encoders.includes("nvenc") && !encoders.includes("vaapi"));

  // Propre à CETTE plateforme : vidéo, son, enregistrement. Ce qui est commun
  // (webcam, dossier des vidéos, reprise, écran pause) est dans Config.
  return (
    <>
      <PanelSection title={t("sec_video")} icon={<IcTv />}>
        <PanelSectionRow>
          <div ref={screenProbe}>
          <DropdownItem label={t("resolution")} selectedOption={st.resolution}
            rgOptions={[
              { data: "720p", label: "720p (1280×720)" },
              { data: "800p", label: "800p (1280×800)" },
              { data: "900p", label: "900p (1600×900)" },
              { data: "1080p", label: "1080p (1920×1080)" },
              { data: "source", label: t("res_source") },
            ]} onChange={(e: any) => pushSt({ resolution: e.data })} />
          </div>
        </PanelSectionRow>
        {/* Inutile sur un écran 16:9 : masquée, sauf si elle est déjà activée
            (Deck branché sur une télé) pour pouvoir la couper. */}
        {(tall !== false || !!st.crop_16_9) && (
          <PanelSectionRow>
            <ToggleField label={t("crop_16_9")} description={t("crop_16_9_desc")}
              checked={!!st.crop_16_9}
              onChange={(v: boolean) => pushSt({ crop_16_9: v })} bottomSeparator="none" />
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <DropdownItem label={t("fps_label")} selectedOption={st.fps}
            rgOptions={[{ data: 30, label: "30 fps" }, { data: 60, label: "60 fps" }]}
            onChange={(e: any) => pushSt({ fps: e.data })} />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField label={t("video_bitrate", { v: st.bitrate })} value={st.bitrate}
            min={1500} max={8000} step={250} showValue={false}
            onChange={(v: number) => pushSt({ bitrate: v })} bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField label={t("keyframe_interval", { v: st.keyframe })} value={st.keyframe}
            min={1} max={5} step={1} showValue={false}
            onChange={(v: number) => pushSt({ keyframe: v })} bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <DropdownItem label={t("encoder")} selectedOption={st.encoder}
            description={encoders.includes("nvenc") ? t("gpu_nvenc")
              : encoders.includes("vaapi") ? t("gpu_vaapi") : t("gpu_software")}
            rgOptions={[
              { data: "auto", label: t("enc_auto") },
              { data: "software", label: t("enc_software") },
              ...(encoders.includes("nvenc")
                ? [{ data: "nvenc", label: t("enc_nvenc") }] : []),
              ...(encoders.includes("vaapi")
                ? [{ data: "vaapi", label: t("enc_vaapi") }] : []),
            ]} onChange={(e: any) => pushSt({ encoder: e.data })} />
        </PanelSectionRow>
        {/* Effort x264 : seulement quand l'encodage se fait au processeur. */}
        {software && (
          <PanelSectionRow>
            <DropdownItem label={t("effort")} selectedOption={st.effort || "balanced"}
              rgOptions={[
                { data: "light", label: t("effort_light") },
                { data: "balanced", label: t("effort_balanced") },
                { data: "quality", label: t("effort_quality") },
              ]} onChange={(e: any) => pushSt({ effort: e.data })} />
          </PanelSectionRow>
        )}
      </PanelSection>
      <PanelSection title={t("sec_audio")} icon={<IcSound />}>
        <PanelSectionRow>
          <SliderField label={t("audio_bitrate", { v: st.audio_bitrate })} value={st.audio_bitrate}
            min={96} max={320} step={16} showValue={false}
            onChange={(v: number) => pushSt({ audio_bitrate: v })} bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField label={t("mic_add")} checked={!!st.mic}
            description={t("mic_add_desc")}
            onChange={(v: boolean) => pushSt({ mic: v })} bottomSeparator="none" />
        </PanelSectionRow>
        {audio && (
          <>
            <PanelSectionRow>
              <DropdownItem label={t("mic_device")} selectedOption={st.mic_device || ""}
                description={audio.mics?.length ? undefined : t("mic_none")}
                rgOptions={deviceOptions(audio.mics, audio.auto_mic, st.mic_device || "")}
                onChange={(e: any) => pushSt({ mic_device: e.data })} />
            </PanelSectionRow>
            <MicTest disabled={!audio.mics?.length} />
            <PanelSectionRow>
              <DropdownItem label={t("game_device")} selectedOption={st.game_device || ""}
                description={t("game_device_desc")}
                rgOptions={deviceOptions(audio.outputs, audio.auto_output, st.game_device || "")}
                onChange={(e: any) => pushSt({ game_device: e.data })} />
            </PanelSectionRow>
          </>
        )}
        {steamcord && (
          <PanelSectionRow>
            <ToggleField label={t("discord_audio")}
              checked={!!st.discord_audio}
              description={t("discord_audio_desc")}
              onChange={(v: boolean) => pushSt({ discord_audio: v })} bottomSeparator="none" />
          </PanelSectionRow>
        )}
        <TtsSoundRow />
        {/* #19 : mixeur, appliqué en direct pendant un live. */}
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.65, lineHeight: 1.35 }}>{t("mix_hint")}</div>
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField label={t("mix_game", { v: st.vol_game ?? 100 })} value={st.vol_game ?? 100}
            min={0} max={150} step={5} showValue={false}
            onChange={(v: number) => pushSt({ vol_game: v })} bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField label={t("mix_mic", { v: st.vol_mic ?? 100 })} value={st.vol_mic ?? 100}
            min={0} max={150} step={5} showValue={false}
            onChange={(v: number) => pushSt({ vol_mic: v })} bottomSeparator="none" />
        </PanelSectionRow>
        {steamcord && (
          <PanelSectionRow>
            <SliderField label={t("mix_discord", { v: st.vol_discord ?? 100 })} value={st.vol_discord ?? 100}
              min={0} max={150} step={5} showValue={false}
              onChange={(v: number) => pushSt({ vol_discord: v })} bottomSeparator="none" />
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <DropdownItem label={t("mic_denoise")} description={t("mic_denoise_desc")}
            selectedOption={st.mic_denoise || "off"}
            rgOptions={[
              { data: "off", label: t("mic_denoise_off") },
              { data: "light", label: t("mic_denoise_light") },
              { data: "strong", label: t("mic_denoise_strong") },
            ]} onChange={(e: any) => pushSt({ mic_denoise: e.data })} />
        </PanelSectionRow>
      </PanelSection>
      <PanelSection title={t("sec_record")} icon={<IcRecord />}>
        <PanelSectionRow>
          <ToggleField label={<><IcRecord /> {t("record_toggle")}</>}
            checked={!!st.record}
            description={t("record_desc")}
            onChange={(v: boolean) => pushSt({ record: v })} bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.6, color: "#fff", lineHeight: 1.5 }}>
            {t("common_in_config")}
          </div>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
}

// Webcam : un seul réglage pour Twitch, YouTube et RTMP (BoneCast #3).
function WebcamSection() {
  const [cam, setCam] = useState<{ found: boolean; name: string } | null>(null);
  const [w, setW] = useState<any>({ on: false, pos: "mr", size: 25, zoom: 100, preview: true, opacity: 0.8,
    full: false, full_start: false, full_buttons: [] });
  useEffect(() => {
    call<[], any>("get_webcam").then((c: any) => {
      setCam(c || null);
      if (c?.settings) setW(c.settings);
    }).catch(() => {});
  }, []);
  const push = (patch: any) =>
    setW((prev: any) => { const next = { ...prev, ...patch };
      call("set_webcam_settings", next).catch(() => {}); return next; });
  const avatar = w.source === "avatar";
  return (
    <PanelSection title={t(avatar ? "sec_avatar" : "sec_webcam")} icon={<IcCam />}>
      <PanelSectionRow>
        <DropdownItem label={t("cam_source")} selectedOption={w.source || "camera"}
          rgOptions={[
            { data: "camera", label: t("cam_source_camera") }, { data: "avatar", label: t("cam_source_avatar") },
          ]} onChange={(e: any) => push({ source: e.data })} />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField label={t(avatar ? "avatar_add" : "webcam_add")} checked={!!w.on}
          description={avatar ? t("avatar_add_desc")
            : cam && !cam.found ? t("webcam_none")
            : cam?.name ? `${t("webcam_add_desc")} — ${t("webcam_found", { name: cam.name })}`
            : t("webcam_add_desc")}
          onChange={(v: boolean) => push({ on: v })} bottomSeparator="none" />
      </PanelSectionRow>
      {/* #18 : avatar PNG, à la même place et à la même taille que la webcam. */}
      {avatar && !!w.on && (
        <>
          <PanelSectionRow><AvatarPicker /></PanelSectionRow>
          <PanelSectionRow>
            <SliderField label={t("avatar_threshold", { v: w.avatar_db ?? -38 })}
              value={(w.avatar_db ?? -38) + 60} min={0} max={45} step={1}
              showValue={false} bottomSeparator="none"
              onChange={(v: number) => push({ avatar_db: v - 60 })} />
            <div style={{ fontSize: 11, color: MUTED, lineHeight: 1.4, margin: "0 2px" }}>{t("avatar_threshold_desc")}</div>
          </PanelSectionRow>
        </>
      )}
      {!!w.on && (
        <>
          <PanelSectionRow>
            <DropdownItem label={t(avatar ? "avatar_pos" : "webcam_pos")} selectedOption={w.pos}
              rgOptions={[
                { data: "tl", label: t("pos_tl") }, { data: "tr", label: t("pos_tr") },
                { data: "ml", label: t("pos_ml") }, { data: "mr", label: t("pos_mr") },
                { data: "bl", label: t("pos_bl") }, { data: "br", label: t("pos_br") },
              ]} onChange={(e: any) => push({ pos: e.data })} />
          </PanelSectionRow>
          <PanelSectionRow>
            <DropdownItem label={t(avatar ? "avatar_size" : "webcam_size")} selectedOption={w.size}
              rgOptions={[
                { data: 15, label: t("webcam_s") }, { data: 20, label: t("webcam_m") },
                { data: 25, label: t("webcam_l") }, { data: 33, label: t("webcam_xl") },
              ]} onChange={(e: any) => push({ size: e.data })} />
          </PanelSectionRow>
          {/* #38 : zoom de la caméra, recadré au centre ; le cadre garde sa taille. */}
          {!avatar && <PanelSectionRow>
            <DropdownItem label={t("webcam_zoom")} description={t("webcam_zoom_desc")}
              selectedOption={w.zoom ?? 100}
              rgOptions={[
                { data: 100, label: t("webcam_zoom_off") }, { data: 125, label: "1.25×" },
                { data: 150, label: "1.5×" }, { data: 200, label: "2×" },
                { data: 250, label: "2.5×" }, { data: 300, label: "3×" },
              ]} onChange={(e: any) => push({ zoom: e.data })} />
          </PanelSectionRow>}
          <PanelSectionRow>
            <ToggleField label={t(avatar ? "avatar_preview" : "webcam_preview")} checked={!!w.preview}
              description={t("webcam_preview_desc")}
              onChange={(v: boolean) => push({ preview: v })} bottomSeparator="none" />
          </PanelSectionRow>
          {!!w.preview && (
            <PanelSectionRow>
              <SliderField label={t("webcam_opacity", { v: Math.round(w.opacity * 100) })}
                value={Math.round(w.opacity * 100)} min={10} max={100} step={5}
                showValue={false} bottomSeparator="none"
                onChange={(v: number) => push({ opacity: v / 100 })} />
            </PanelSectionRow>
          )}
          {/* #24 : webcam plein écran, en option (la caméra est alors lue en 720p). */}
          {!avatar && <PanelSectionRow>
            <ToggleField label={t("webcam_full")} checked={!!w.full} description={t("webcam_full_desc")}
              onChange={(v: boolean) => push({ full: v })} bottomSeparator="none" />
          </PanelSectionRow>}
          {!avatar && !!w.full && (
            <>
              <PanelSectionRow>
                <ToggleField label={t("webcam_full_start")} checked={!!w.full_start}
                  onChange={(v: boolean) => push({ full_start: v })} bottomSeparator="none" />
              </PanelSectionRow>
              <ShortcutSetting label={t("webcam_full_shortcut")} desc={t("webcam_full_shortcut_desc")}
                color={TWITCH} buttons={w.full_buttons || []}
                save={async (ids) => {
                  const r: any = await call<[any], any>("set_webcam_settings", { full_buttons: ids }).catch(() => null);
                  if (r?.ok) setW(r.settings);
                  return r;
                }} />
            </>
          )}
        </>
      )}
    </PanelSection>
  );
}

// Interrupteur rapide sur les onglets Live : même réglage global que Config.
// Pendant un live où la caméra est incrustée, la couper/la remettre est
// immédiat ; sinon le choix vaut pour le prochain live.
function WebcamQuick() {
  const [cam, setCam] = useState<any>(null);
  const load = () => call<[], any>("get_webcam").then((c: any) => setCam(c || null)).catch(() => {});
  useEffect(() => { load(); const id = setInterval(load, 5000); return () => clearInterval(id); }, []);
  const avatar = cam?.settings?.source === "avatar";
  if (avatar ? !cam.avatar_ready : !cam?.found && !cam?.lost) return null;
  const on = !!cam.settings?.on;
  // Seule l'image partie avec le live peut être coupée ou remise en direct.
  const other = cam.streaming && on && (!cam.live || cam.live_source !== cam.settings?.source);
  const desc = avatar ? (other ? t("webcam_next_live") : t("avatar_add_desc")) : cam.lost ? t("webcam_lost") : other ? t("webcam_next_live")
    : `${t("webcam_found", { name: cam.name })} — ${t("webcam_more_in_config")}`;
  return (
    <PanelSection title={t(avatar ? "sec_avatar" : "sec_webcam")} icon={<IcCam />}>
      <PanelSectionRow>
        <ToggleField label={t(avatar ? "avatar_add" : "webcam_add")} checked={on} description={desc} bottomSeparator="none"
          onChange={(v: boolean) => {
            setCam((c: any) => ({ ...c, settings: { ...c.settings, on: v } }));
            call<[any], any>("set_webcam_settings", { on: v })
              .then((r: any) => r?.settings && setCam((c: any) => ({ ...c, settings: r.settings, live: !!r.live })))
              .catch(() => {});
          }} />
      </PanelSectionRow>
    </PanelSection>
  );
}

// #7 : pastille « en direct » par-dessus le jeu, visible par le streamer seul.
function LiveBarSection() {
  const [b, setB] = useState<any>({ on: false, pos: "tc", status: true, timer: true, opacity: 0.7 });
  useEffect(() => {
    call<[], any>("get_config").then((c: any) => c?.livebar && setB(c.livebar)).catch(() => {});
  }, []);
  const push = (patch: any) =>
    setB((prev: any) => { const next = { ...prev, ...patch };
      call("set_livebar", next).catch(() => {}); return next; });
  return (
    <PanelSection title={t("sec_livebar")} icon={<IcBroadcast />}>
      <PanelSectionRow>
        <ToggleField label={t("livebar_on")} description={t("livebar_desc")} checked={!!b.on}
          onChange={(v: boolean) => push({ on: v })} bottomSeparator="none" />
      </PanelSectionRow>
      {!!b.on && (
        <>
          <PanelSectionRow>
            <DropdownItem label={t("position")} selectedOption={b.pos}
              rgOptions={["tl", "tc", "tr", "bl", "bc", "br"].map(p => ({ data: p, label: t("pos_" + p) }))}
              onChange={(e: any) => push({ pos: e.data })} />
          </PanelSectionRow>
          <PanelSectionRow>
            <ToggleField label={t("livebar_status")} checked={!!b.status}
              onChange={(v: boolean) => push({ status: v })} bottomSeparator="none" />
          </PanelSectionRow>
          <PanelSectionRow>
            <ToggleField label={t("livebar_timer")} checked={!!b.timer}
              onChange={(v: boolean) => push({ timer: v })} bottomSeparator="none" />
          </PanelSectionRow>
          <PanelSectionRow>
            <SliderField label={t("livebar_opacity", { v: Math.round(b.opacity * 100) })}
              value={Math.round(b.opacity * 100)} min={10} max={100} step={5}
              showValue={false} bottomSeparator="none"
              onChange={(v: number) => push({ opacity: v / 100 })} />
          </PanelSectionRow>
        </>
      )}
    </PanelSection>
  );
}

// Réglages communs aux lives : dossier des vidéos, reprise, écran pause.
// #28 : alertes d'un service (Alert Box de StreamElements, Streamlabs…),
// posées sur l'image du live seulement. L'adresse contient le jeton du
// service : elle n'est jamais renvoyée par le backend, comme une clé de stream.
function AlertsSetting() {
  const [al, setAl] = useState<any>({});
  const [urlInput, setUrlInput] = useState("");
  const [msg, setMsg] = useState("");
  const refresh = () =>
    call<[], any>("get_config").then((c: any) => setAl(c?.alerts || {})).catch(() => {});
  useEffect(() => { refresh(); }, []);
  const save = async (patch: any) => {
    setMsg("");
    const r: any = await call<[any], any>("set_alerts", patch).catch(() => null);
    if (!r?.ok) setMsg(r?.error === "invalid_url" ? t("err_alerts_url") : t("err_generic"));
    else { setAl(r.alerts || {}); if (patch.url !== undefined) setMsg(t("custom_saved")); }
  };
  return (
    <>
      <PanelSectionRow>
        <div style={{ fontSize: 11, opacity: 0.75, color: "#fff", lineHeight: 1.5 }}>
          {t("alerts_intro")}
        </div>
      </PanelSectionRow>
      <PanelSectionRow>
        <TextField label={t("alerts_url_label")} value={urlInput} bIsPassword
          placeholder={al.url_set ? t("alerts_saved_for", { host: al.host || "?" }) : "https://…"}
          onChange={(e: any) => setUrlInput(e?.target?.value ?? "")} />
      </PanelSectionRow>
      <PanelSectionRow>
        <Focusable flow-children="row" navEntryPreferPosition={NavEntryPositionPreferences.MAINTAIN_X} style={{ display: "flex", gap: 6, width: "100%" }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <ActionCard color={TWITCH} disabled={!urlInput.trim()}
              onClick={() => { save({ url: urlInput }); setUrlInput(""); }}>
              <IcSave /> {t("custom_save")}
            </ActionCard>
          </div>
          {al.url_set && (
            <div style={{ flex: 1, minWidth: 0 }}>
              <ActionCard color={DANGER} onClick={() => { setUrlInput(""); save({ url: "" }); }}>
                {t("custom_clear")}
              </ActionCard>
            </div>
          )}
        </Focusable>
      </PanelSectionRow>
      {al.url_set && (
        <PanelSectionRow>
          <ToggleField label={t("alerts_show")} description={t("alerts_help")}
            checked={!!al.on} onChange={(v: boolean) => save({ on: v })} />
        </PanelSectionRow>
      )}
      {msg && <PanelSectionRow><div style={{ fontSize: 11, color: "#fff" }}>{msg}</div></PanelSectionRow>}
    </>
  );
}

function StreamCommonSection() {
  return (
    <PanelSection title={t("sec_stream_common")} icon={<IcBroadcast />}>
      {/* Où vont les enregistrements : stockage interne, carte SD, disque externe (#1). */}
      <RecordLocation />
      <ResumeWindow />
      <AlertsSetting />
      {/* Écran pause perso : image déposée à la main depuis le mode Bureau. */}
      <PanelSectionRow>
        <div style={{ fontSize: 11, opacity: 0.75, color: "#fff", lineHeight: 1.5 }}>
          {t("brb_custom_hint")}
        </div>
      </PanelSectionRow>
    </PanelSection>
  );
}

// Auto-update basé sur les releases GitHub (comme le reste de la suite).
function UpdaterSection() {
  const [auto, setAuto] = useState(true);
  const [status, setStatus] = useState<
    "idle" | "checking" | "available" | "uptodate" | "updated" | "installing" | "failed" | "needsrestart">("idle");
  const [updErr, setUpdErr] = useState("");
  const [latest, setLatest] = useState("");
  const [current, setCurrent] = useState("");
  const [url, setUrl] = useState("");

  useEffect(() => {
    call<[], boolean>("get_autoupdate").then((v) => setAuto(!!v)).catch(() => {});
    call<[], string>("get_version").then((v) => setCurrent(v || "")).catch(() => {});
  }, []);

  const doCheck = async () => {
    setStatus("checking");
    try {
      const info: any = await call<[], any>("check_update");
      setCurrent(info?.current || "");
      if (info?.update_available) {
        setLatest(String(info.latest).replace(/^v/i, "")); setUrl(info.url); setStatus("available");
      } else setStatus("uptodate");
    } catch { setStatus("idle"); }
  };
  const doInstall = async () => {
    setStatus("installing");                    // le backend décompresse + recharge
    // Échec → {ok:false, error} : on l'affiche au lieu de rester sur « Installation… ».
    try {
      const r: any = await call<[string], any>("apply_update", url);
      if (!(r === true || r?.ok)) { setUpdErr(r?.error || ""); setStatus("failed"); return; }
      // Les fichiers sont écrits — mais rien n'est chargé pour autant : le
      // backend ne peut pas redémarrer plugin_loader (mesuré le 22/09 : les
      // bibliothèques du bundle PyInstaller du loader, léguées à nos backends,
      // empêchent `systemctl` de démarrer ; et sans elles, polkit refuse
      // l'unité système à un plugin non root). Le loader, LUI, est root : sa route interne
      // loader/reload_plugin arrête le backend, le réimporte depuis les
      // fichiers neufs et fait recharger dist/index.js au frontend. Ce n'est
      // PAS utilities/install_plugin, la route du Store, qui se perd sur un
      // 404 deckbrew et laisse une modale figée (13/09).
      const backend: any = (window as any).DeckyBackend;
      if (backend?.call) {
        try {
          await backend.call("loader/reload_plugin", "BoneCast");
            // Le panneau à l'écran n'est PAS remonté par le rechargement : Steam
            // garde l'arbre React déjà monté, et il restait donc figé sur
            // « Installation… » — vu à l'écran le 22/09, alors même que le
            // plugin venait d'être réimporté des deux côtés. C'est très
            // exactement le « je clique et il ne se passe rien » de #52, donc on
            // finit le parcours nous-mêmes. Le nouveau code sert dès la
            // prochaine ouverture du menu.
            // Finir sur « À jour (x) » ne se distinguait pas d'un clic resté
            // sans effet (Steamcord #52, 24/09) : un état à part dit que ça a
            // marché, et quoi faire.
          setCurrent(latest);
          setStatus("updated");
          return;
        } catch { /* Decky trop ancien : route absente */ }
      }
      setStatus("needsrestart");
    } catch { setStatus("failed"); }
  };
  const onToggle = (v: boolean) => {
    setAuto(v); call<[boolean], boolean>("set_autoupdate", v).catch(() => {});
  };

  const label =
    status === "checking" ? t("upd_checking")
    : status === "installing" ? t("upd_installing")
    : status === "available" ? t("upd_install", { v: latest })
    : status === "uptodate" ? t("upd_uptodate", { v: current })
    : status === "updated" ? t("upd_done", { v: current })
    : status === "failed" ? t("upd_failed")
    : status === "needsrestart" ? t("upd_needs_restart")
    : t("upd_check");

  return (
    <PanelSection title={t("updates_title")} icon={<IcUpdate />}>
      <PanelSectionRow>
        <ToggleField label={t("upd_auto")} checked={auto}
          description={t("upd_auto_desc")}
          onChange={onToggle} bottomSeparator="none" />
      </PanelSectionRow>
      <PanelSectionRow>
        <ActionCard color={TWITCH} onClick={status === "available" ? doInstall : doCheck}>
          <IcRefresh /> {label}
        </ActionCard>
      </PanelSectionRow>
      {status === "updated" ? (
        <PanelSectionRow>
          <div style={{ fontSize: 11, color: "#23a55a", lineHeight: 1.35 }}>{t("upd_done_note", { v: current })}</div>
        </PanelSectionRow>
      ) : null}
      {status === "failed" && updErr ? (
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.8, wordBreak: "break-word" }}>{updErr}</div>
        </PanelSectionRow>
      ) : null}
    </PanelSection>
  );
}

// Comptes connectés : une ligne par plateforme (icône, nom, « Se déconnecter »).
// Rangés dans ⚙ plutôt que dans Live : pas de déconnexion par erreur en direct.
function AccountRow({ icon, color, name, onLogout }: any) {
  return (
    <PanelSectionRow>
      <ActionCard color={DANGER} center={false} onClick={onLogout}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, width: "100%", minWidth: 0 }}>
          <span aria-hidden="true" style={{ color: color === TWITCH ? TWITCH_TEXT : color, display: "flex", flexShrink: 0 }}>{icon}</span>
          <span style={{ flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis",
            overflowWrap: "anywhere", textAlign: "left", fontWeight: 600 }}>{name}</span>
          <span style={{ display: "flex", alignItems: "center", gap: 4, flexShrink: 0,
            fontSize: 12, opacity: 0.8 }}>
            <IcLogout /> {t("logout_short")}
          </span>
        </div>
      </ActionCard>
    </PanelSectionRow>
  );
}

function AccountsSection() {
  const [tw, setTw] = useState<any>(null);
  const [yt, setYt] = useState<any>(null);
  const load = () => call<[], any>("get_config").then((c: any) => {
    setTw(c?.logged_in ? { name: c?.login ? `@${c.login}` : "Twitch" } : null);
    setYt(c?.youtube?.logged_in ? { name: c?.youtube?.channel || "YouTube" } : null);
  }).catch(() => {});
  useEffect(() => { load(); }, []);
  if (!tw && !yt) return null;
  return (
    <PanelSection title={t("accounts_title")} icon={<IcPeople />}>
      {tw && <AccountRow icon={<FaTwitch />} color={TWITCH} name={tw.name}
        onLogout={() => call("logout").then(load).catch(() => {})} />}
      {yt && <AccountRow icon={<FaYoutube />} color={YOUTUBE} name={yt.name}
        onLogout={() => call("yt_logout").then(load).catch(() => {})} />}
    </PanelSection>
  );
}

// Steamcord #156: one file to attach to an issue, in the Downloads folder.
function LogsSection() {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState("");
  const save = async () => {
    if (busy) return;
    setBusy(true); setResult("");
    try {
      const r = await call<[], any>("save_logs");
      setResult(r?.ok ? t("logs_saved", { path: r.path }) : t("logs_failed"));
    } catch { setResult(t("logs_failed")); }
    setBusy(false);
  };
  return (
    <PanelSection title={t("logs_title")} icon={<IcSave />}>
      <PanelSectionRow>
        <ActionCard color={TWITCH} onClick={save}><IcSave /> {t("logs_save")}</ActionCard>
      </PanelSectionRow>
      <PanelSectionRow>
        <div role="status" style={{ fontSize: 11, opacity: 0.8, lineHeight: 1.4, overflowWrap: "anywhere" }}>{result || t("logs_desc")}</div>
      </PanelSectionRow>
    </PanelSection>
  );
}

// À propos (bas de l'onglet Config, comme Steamcord).
function AboutSection() {
  const [version, setVersion] = useState("");
  useEffect(() => {
    call<[], string>("get_version").then((v) => setVersion(v || "")).catch(() => {});
  }, []);
  const open = (url: string) => { try { (window as any).SteamClient?.URL?.ExecuteSteamURL?.("steam://openurl/" + url); } catch {} };
  return (
    <PanelSection title={t("about_title")} icon={<IcInfo />}>
      <PanelSectionRow>
        <div style={{ fontSize: 11, color: "#aaa", lineHeight: 1.6 }}>
          <div><b style={{ color: "#fff" }}>BoneCast</b>{version ? ` v${version}` : ""}</div>
          <div>{t("by")} <span style={{ color: TWITCH_TEXT }}>Necrosiak</span></div>
        </div>
      </PanelSectionRow>
      <PanelSectionRow>
        <ActionCard color={TWITCH} onClick={() => open("https://github.com/Necrosiak/BoneCast")}>
          <IcGithub /> GitHub
        </ActionCard>
      </PanelSectionRow>
    </PanelSection>
  );
}

// L'entrée « BoneCast » du menu principal Steam est facultative ; le panneau
// d'accès rapide reste disponible quand elle est retirée (Steamcord #86).
function MenuEntrySection() {
  const [on, setOn] = useState(menuEntryEnabled);
  return (
    <PanelSection title={t("sec_menu")} icon={<IcTv />}>
      <PanelSectionRow>
        <ToggleField label={t("menu_entry")} description={t("menu_entry_desc")} checked={on}
          onChange={(v: boolean) => { setOn(v); setMenuEntryEnabled(v); }} bottomSeparator="none" />
      </PanelSectionRow>
    </PanelSection>
  );
}

function ConfigSection({ expanded }: { expanded?: boolean }) {
  return (
    <>
      {!expanded && <Plain>
        <ActionCard onClick={() => { selectTab({ platform: lastStreamPlatform(), tab: "live" }); openExpanded(); }}>
          {t("view_expanded")}
        </ActionCard>
      </Plain>}
      <WebcamSection />
      <LiveBarSection />
      <StreamCommonSection />
      <MenuEntrySection />
      <AccountsSection />
      <UpdaterSection />
      <LogsSection />
      <AboutSection />
    </>
  );
}

// ── Onglet VISIONNAGE : lives Twitch au-dessus du jeu ───────────────────────
function WatchSection() {
  const [watch, setWatch] = useState<any>({ streams: [], layout: "corner_br", scale: 1,
    opacity: 0.5, max_fps: 30, audio: "", volume: 1 });
  const [input, setInput] = useState("");
  const [watching, setWatching] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [followed, setFollowed] = useState<any[]>([]);
  const [followedBusy, setFollowedBusy] = useState(true);
  const [followedError, setFollowedError] = useState("");

  const refreshFollowed = async () => {
    setFollowedBusy(true); setFollowedError("");
    try {
      const r: any = await call("get_followed_live");
      if (r?.ok) setFollowed(Array.isArray(r.streams) ? r.streams : []);
      else setFollowedError(r?.error === "missing_follow_scope" ? t("watch_followed_reconnect")
        : r?.error === "not_logged_in" ? t("watch_followed_login") : t("watch_followed_failed"));
    } catch { setFollowedError(t("watch_followed_failed")); }
    finally { setFollowedBusy(false); }
  };

  useEffect(() => {
    call<[], any>("get_config").then((c: any) => {
      if (c?.watch) setWatch((old: any) => ({ ...old, ...c.watch }));
      setInput(Array.isArray(c?.watch?.streams) ? c.watch.streams.join(", ") : "");
      setWatching(!!c?.watching);
    }).catch(() => {});
    refreshFollowed();
  }, []);

  const streamList = (value: string) => [...new Set(value.split(/[\s,]+/)
    .map((v) => v.trim().replace(/^@/, "").toLowerCase())
    .filter((v) => /^[a-z0-9_]{1,25}$/.test(v)))].slice(0, 4);
  const push = (patch: any) => setWatch((old: any) => {
    const next = { ...old, ...patch };
    call("set_watch_settings", next).catch(() => {});
    return next;
  });
  const saveStreams = async () => {
    const streams = streamList(input);
    const had = Array.isArray(watch.streams) && watch.streams.length > 0;
    const audio = streams.includes(watch.audio) ? watch.audio : !had && streams.length ? streams[0] : "";
    const next = { ...watch, streams, audio };
    setWatch(next);
    const r: any = await call("set_watch_settings", next);
    if (!r?.ok) setMsg("⚠️ " + (r?.error || t("watch_save_failed")));
    else setMsg(next.streams.length ? "" : t("watch_need_stream"));
    return r;
  };
  const playFollowed = async (login: string) => {
    const selected = streamList(input);
    const next = selected.includes(login)
      ? selected.filter((value) => value !== login)
      : selected.length < 4 ? [...selected, login] : selected;
    setInput(next.join(", "));
    // Premier live lancé : son activé d'office (le user s'attend à l'entendre,
    // la liste « Son » est tout en bas du QAM). Ensuite on respecte son choix.
    const audio = next.includes(watch.audio) ? watch.audio
      : !selected.length && next.length ? next[0] : "";
    const nextWatch = { ...watch, streams: next, audio };
    setWatch(nextWatch);
    setBusy(true); setMsg("");
    try {
      const saved: any = await call("set_watch_settings", nextWatch);
      if (!saved?.ok) { setMsg("⚠️ " + (saved?.error || t("watch_save_failed"))); return; }
      if (!next.length && watching) {
        await call("stop_watch"); setWatching(false); return;
      }
      if (next.length && !watching) {
        const started: any = await call("start_watch");
        if (started?.ok) setWatching(true);
        else setMsg("⚠️ " + (started?.error || t("watch_start_failed")));
      }
    } finally { setBusy(false); }
  };
  const toggle = async () => {
    setBusy(true); setMsg("");
    try {
      if (watching) {
        await call("stop_watch"); setWatching(false);
      } else {
        const saved: any = await saveStreams();
        if (!saved?.ok) return;
        const r: any = await call("start_watch");
        if (r?.ok) setWatching(true);
        else setMsg(r?.error === "no_watch_stream" ? t("watch_need_stream")
          : "⚠️ " + (r?.error || t("watch_start_failed")));
      }
    } finally { setBusy(false); }
  };
  const count = Array.isArray(watch.streams) ? watch.streams.length : 0;
  // Un son qui pointe vers une chaîne retirée vaut « muet » : le helper ne
  // joue que le son d'un flux affiché.
  const audioOn = count > 0 && !!watch.audio && watch.streams.includes(watch.audio);
  const layouts: any = {
    1: [["corner_br", t("watch_corner")], ["corner_tr", t("watch_corner_top")],
        ["corner_bl", t("watch_corner_left")], ["corner_tl", t("watch_corner_top_left")],
        ["side_right", t("watch_side")], ["side_left", t("watch_side_left")], ["full", t("watch_full")]],
    2: [["side_by_side", t("watch_side_by_side")], ["stacked", t("watch_stacked")],
        ["stacked_left", t("watch_stacked_left")], ["pip", t("watch_pip")]],
    3: [["one_plus_two", "1 + 2"], ["row", t("watch_row")], ["column", t("watch_column")], ["column_left", t("watch_column_left")]],
    4: [["grid", t("watch_grid")], ["one_plus_three", "1 + 3"], ["row", t("watch_row")]],
  };
  return (
    <PanelSection title={t("watch_title")} icon={<EyeIcon />}>
      <PanelSectionRow><div style={{ fontSize: 11, opacity: 0.75 }}>
        {t("watch_intro")}
      </div></PanelSectionRow>
      <PanelSectionRow><div style={{ width: "100%" }}>
        <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 6 }}>{t("watch_followed_title")}</div>
        <ActionCard color={TWITCH} disabled={followedBusy} onClick={refreshFollowed}>
          <IcRefresh /> {followedBusy ? "…" : t("watch_followed_refresh")}
        </ActionCard>
      </div></PanelSectionRow>
      {followedError && <PanelSectionRow><div style={{ fontSize: 11, color: "#ffcc8a" }}>{followedError}</div></PanelSectionRow>}
      {!followedBusy && !followedError && followed.length === 0 && <PanelSectionRow><div style={{ fontSize: 11, opacity: 0.7 }}>
        {t("watch_followed_empty")}
      </div></PanelSectionRow>}
      {followed.map((live: any) => {
        const selected = streamList(input).includes(live.login);
        const full = !selected && streamList(input).length >= 4;
        const detail = [live.game, live.title].filter(Boolean).join(" — ");
        const thumbnail = String(live.thumbnail || "").replace("{width}", "160").replace("{height}", "90");
        const viewers = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 }).format(Number(live.viewers) || 0);
        return <PanelSectionRow key={live.login}>
          <ActionCard color={TWITCH} active={selected} disabled={full} center={false}
            onClick={() => playFollowed(live.login)}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0, width: "100%", textAlign: "left" }}>
              <div style={{ width: 82, height: 46, flex: "0 0 auto", position: "relative", overflow: "hidden", borderRadius: 6, background: "rgba(0,0,0,0.35)" }}>
                {thumbnail && <img src={thumbnail} alt="" style={{ display: "block", width: "100%", height: "100%", objectFit: "cover" }} />}
                <span style={{ position: "absolute", left: 4, bottom: 3, padding: "1px 3px", borderRadius: 2, background: "#e91916", color: "#fff", fontSize: 8, fontWeight: 800, letterSpacing: 0.3 }}>LIVE</span>
              </div>
              <div style={{ minWidth: 0, flex: 1 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 4, minWidth: 0, fontWeight: 700 }}>
                  <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{live.name}</span>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 2, opacity: 0.65, fontWeight: 400, fontSize: 10, whiteSpace: "nowrap" }}><EyeIcon /> {viewers}</span>
                </div>
                <div style={{ fontSize: 10, opacity: 0.65, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>@{live.login}{detail ? " · " + detail : ""}</div>
              </div>
            </div>
          </ActionCard>
        </PanelSectionRow>;
      })}
      <PanelSectionRow>
        <TextField label={t("watch_channels")} value={input}
          placeholder="channel1, channel2" onChange={(e: any) => setInput(e?.target?.value ?? "")}
          onBlur={() => { saveStreams(); }} />
      </PanelSectionRow>
      <PanelSectionRow>
        <ActionCard color={TWITCH} disabled={busy} onClick={toggle}>
          <IcBroadcast /> {busy ? "…" : watching ? t("watch_stop") : t("watch_start")}
        </ActionCard>
      </PanelSectionRow>
      {msg && <PanelSectionRow><div style={{ fontSize: 11, color: "#ffb4b4" }}>{msg}</div></PanelSectionRow>}
      {count > 0 && <>
        <PanelSectionRow>
          <DropdownItem label={t("watch_layout")} selectedOption={watch.layout}
            rgOptions={(layouts[count] || layouts[1]).map(([data, label]: any) => ({ data, label }))}
            onChange={(e: any) => push({ layout: e.data })} />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField label={t("watch_scale", { v: Math.round(watch.scale * 100) })}
            value={watch.scale * 100} min={40} max={160} step={5} showValue={false}
            onChange={(v: number) => push({ scale: v / 100 })} bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField label={t("watch_opacity", { v: Math.round(watch.opacity * 100) })}
            value={watch.opacity * 100} min={15} max={100} step={5} showValue={false}
            onChange={(v: number) => push({ opacity: v / 100 })} bottomSeparator="none" />
        </PanelSectionRow>
        <PanelSectionRow>
          <DropdownItem label={t("watch_fps")} selectedOption={watch.max_fps}
            rgOptions={[{ data: 30, label: "30 fps" }, { data: 60, label: "60 fps" }]}
            onChange={(e: any) => push({ max_fps: e.data })} />
        </PanelSectionRow>
        <PanelSectionRow>
          <DropdownItem label={t("watch_audio")} selectedOption={audioOn ? watch.audio : ""}
            rgOptions={[{ data: "", label: t("watch_audio_off") },
              ...watch.streams.map((s: string) => ({ data: s, label: t("watch_audio_of", { v: s }) }))]}
            onChange={(e: any) => push({ audio: e.data })} />
        </PanelSectionRow>
        {audioOn && <PanelSectionRow>
          <SliderField label={t("watch_volume", { v: Math.round(watch.volume * 100) })}
            value={watch.volume * 100} min={0} max={150} step={5} showValue={false}
            onChange={(v: number) => push({ volume: v / 100 })} bottomSeparator="none" />
        </PanelSectionRow>}
      </>}
    </PanelSection>
  );
}

const LAST_PLATFORM_KEY = "bonecast_last_platform";

// #21 : trois espaces en haut — Stream (Twitch, YouTube, RTMP), Sortie
// (réglages communs aux trois) et Config.
type Platform = StreamPlatform | "output" | "config";
const isStreamPlatform = (p: Platform): p is StreamPlatform => p === "twitch" || p === "youtube" || p === "custom";
function lastStreamPlatform(): StreamPlatform {
  try {
    const v = localStorage.getItem(LAST_PLATFORM_KEY);
    return v === "youtube" || v === "custom" ? v : "twitch";
  } catch { return "twitch"; }
}
type Tab = "live" | "watch" | "chat" | "settings";
type Selection = { platform: Platform; tab: Tab };
const SELECTION_EVENT = "bonecast-navigation";
let selection: Selection = { platform: (() => {
  try {
    const v = localStorage.getItem(LAST_PLATFORM_KEY);
    return v === "youtube" || v === "custom" ? v : "twitch";
  }
  catch { return "twitch"; }
})(), tab: "live" };
function useSelection(): [Selection, (value: Selection) => void] {
  const [value, update] = useState(selection);
  useEffect(() => {
    const sync = () => update(selection);
    window.addEventListener(SELECTION_EVENT, sync);
    sync();
    return () => window.removeEventListener(SELECTION_EVENT, sync);
  }, []);
  return [value, selectTab];
}
function selectTab(next: Selection) {
  selection = next;
  if (isStreamPlatform(next.platform)) try { localStorage.setItem(LAST_PLATFORM_KEY, next.platform); } catch {}
  window.dispatchEvent(new Event(SELECTION_EVENT));
}
// #32 : Stream = Live, Chat, Visionnage ; la plateforme se choisit DANS l'onglet.
// Un seul catalogue et les MÊMES composants pour le menu rapide et la vue étendue.
const streamTabs = (): { tab: Tab; label: string; icon: any }[] => [
  { tab: "live", label: t("tab_live"), icon: <IcBroadcast /> },
  { tab: "chat", label: t("tab_chat"), icon: <IcChat /> },
  { tab: "watch", label: t("tab_watch"), icon: <EyeIcon /> },
];
const sectionId = (v: Selection) => isStreamPlatform(v.platform) ? "stream:" + v.tab : v.platform;
function selectSection(id: string) {
  if (id === "output" || id === "config") selectTab({ platform: id, tab: "settings" });
  else selectTab({ platform: lastStreamPlatform(), tab: id.split(":")[1] as Tab });
}
function SectionContent({ platform, tab, expanded }: Selection & { expanded?: boolean }) {
  if (platform === "config") return <ConfigSection expanded={expanded} />;
  if (platform === "output") return <StreamSettings platform={lastStreamPlatform()} />;
  if (tab === "watch") return <WatchSection />;
  if (tab === "chat") return <ChatTab />;
  return <LiveTab />;
}
const Modal = ModalRoot as any;
let expandedModal: { Close: () => void } | null = null;
let openingExpanded = false;
function ExpandedContent({ closeModal }: { closeModal?: () => void }) {
  const [value] = useSelection();
  useEffect(() => () => { expandedModal = null; openingExpanded = false; }, []);
  const sections: ExpandedSection[] = [
    ...streamTabs().map(({ tab, label, icon }) => ({ id: "stream:" + tab, label, icon, color: TWITCH })),
    { id: "output", label: t("tab_output"), icon: <IcSliders />, color: TWITCH },
    { id: "config", label: t("tab_config"), icon: <IcGear />, color: TWITCH },
  ];
  const id = sectionId(value);
  return <Modal closeModal={closeModal} onCancel={closeModal} bAllowFullSize>
    <ExpandedFrame brand="BoneCast" icon={<BoneCastIcon />} sections={sections}
      selected={id} onSelect={selectSection}
      onClose={() => closeModal?.()} closeLabel={t("view_close")}>
      <Kit>
        <Plain><StatusBox /></Plain>
        <SectionContent key={id} {...value} expanded />
      </Kit>
    </ExpandedFrame>
  </Modal>;
}
function openExpanded() {
  if (openingExpanded || expandedModal) return;
  openingExpanded = true;
  try { Navigation.CloseSideMenus(); expandedModal = showModal(<ExpandedContent />); }
  catch (error) { openingExpanded = false; console.error("[BoneCast] expanded view", error); }
}
const deferredExpanded = deferredView(openExpanded);
function BoneCastRoute() {
  useEffect(() => {
    Navigation.NavigateBack();
    deferredExpanded.schedule();
  }, []);
  return null;
}
function Content() {
  const [value] = useSelection();
  const [focus, setFocus] = useState<string | null>(null);
  const id = sectionId(value);
  const inStream = isStreamPlatform(value.platform);
  const button = (key: string, label: any, active: boolean, target = key) =>
    <TabBtn key={key} active={active} sub={key.includes(":")} focused={focus === key} onClick={() => selectSection(target)}
      onFocus={() => setFocus(key)} onBlur={() => setFocus(null)}>{label}</TabBtn>;
  return <Kit>
    <Plain>
      <StatusBox />
      <TabRow>
        {button("stream", <><IcBroadcast /> {t("tab_stream")}</>, inStream, "stream:live")}
        {button("output", <><IcSliders /> {t("tab_output")}</>, id === "output")}
        {button("config", <><IcGear /> {t("tab_config")}</>, id === "config")}
      </TabRow>
      {inStream && <TabRow sub>{streamTabs().map(({ tab, label, icon }) =>
        button("stream:" + tab, <>{icon} {label}</>, id === "stream:" + tab))}</TabRow>}
    </Plain>
    <SectionContent key={id} {...value} />
  </Kit>;
}

// Notif native Steam (DisplayClientNotification, type 1 = popup + son). Le
// toaster Decky crée des entrées SANS notification_type qui ne s'affichent pas
// et font PLANTER le panneau de notifs Steam sur ce build — c'est le constat
// déjà fait dans Steamcord, SkullKey et le Toolkit, où ce helper existe depuis
// longtemps ; BoneCast était le seul à ne pas l'avoir.
// Mode streamer — contrat PARTAGÉ avec Steamcord, SkullKey et BC250 Toolkit
// (tous dans le même contexte JS de Steam) : window.__necroStreamer.sources =
// { source: bool }, réglage localStorage « necro_streamer_mode » (auto | always
// | off, réglable dans Steamcord), événement « necro-streamer-change ».
// Pendant un live ou un enregistrement, un toast Steam s'imprime dans la vidéo
// capturée : on le retient jusqu'à la fin.
function setLiveSource(name: string, live: boolean) {
  const w = window as any;
  const g = (w.__necroStreamer ||= { sources: {} });
  if (!!g.sources[name] === live) return;
  g.sources[name] = live;
  window.dispatchEvent(new Event("necro-streamer-change"));
}
function streamerActive(): boolean {
  let mode = "auto";
  try { mode = localStorage.getItem("necro_streamer_mode") || "auto"; } catch {}
  if (mode === "off") return false;
  if (mode === "always") return true;
  return Object.values((window as any).__necroStreamer?.sources || {}).some(Boolean);
}
const STREAMER_RETRY_MS = 15000;

function notify(data: { title?: string; body: string; duration?: number; clickKey?: string; onClick?: () => void; urgent?: boolean }): boolean {
  // Une alerte de live perdu doit sortir même si le mode streamer est forcé :
  // sinon l'utilisateur ne sait jamais qu'il n'est plus à l'antenne.
  if (!data.urgent && streamerActive()) {
    setTimeout(() => notify(data), STREAMER_RETRY_MS);
    return true;
  }
  try {
    if (data.clickKey && data.onClick && notifyClickable("bonecast", data.clickKey,
      data.title || "BoneCast", data.body, data.onClick)) return true;
    const App = (window as any).App;
    const steamid = App?.GetCurrentUser?.()?.strSteamID || App?.m_CurrentUser?.strSteamID || "";
    // steamid OBLIGATOIRE : sans lui l'entrée est malformée et fait planter le
    // panneau de notifs Steam → mieux vaut ne rien notifier.
    const notifications = (window as any).SteamClient?.ClientNotifications;
    const display = notifications?.DisplayClientNotification;
    if (!steamid || typeof display !== "function") return false;
    display.call(notifications,
      1,
      JSON.stringify({ title: data.title || "BoneCast", body: data.body, state: "active", steamid }),
      () => {},
    );
    return true;
  } catch (e) { console.error("[BoneCast] notify failed", e); return false; }
}

// ── Auto-update : le frontend ne fait que PRÉVENIR ───────────────────────────
// C'est le backend qui installe (il en a le droit : le dossier du plugin est à
// root, mais les fichiers dedans nous appartiennent). Lui seul ne peut pas
// notifier — d'où ce relais.
//
// ⛔ Surtout NE PAS appeler `DeckyBackend.call('utilities/install_plugin', …)` :
// c'est la route du Store Decky. Elle décompresse, puis déclare l'install à
// plugins.deckbrew.xyz, qui ne connaît pas nos plugins → 404 → la suite ne
// s'exécute pas : fichiers écrits, plugin jamais rechargé, et une modale
// « Mise à jour en cours » figée en travers de l'interface Steam. Mesuré le
// 13/09 sur BC250-Toolkit.
const UPDATE_POLL_MS = 5000;
const UPDATE_POLL_TRIES = 36; // 3 min, le temps qu'un démarrage à froid finisse

async function reportFailedUpdate() {
  for (let i = 0; i < UPDATE_POLL_TRIES; i++) {
    let notice: any = null;
    try {
      notice = await call<[], any>("take_pending_update");
    } catch {
      // Backend pas encore joignable : ce n'est pas un échec, on repasse.
    }
    if (notice?.version) {
      const body = notice.reload
        ? `Update ${notice.version} installed — it becomes active the next time Steam starts.`
        : `Update ${notice.version} could not be installed automatically. `
          + "Install it from Decky → Developer → Install plugin from URL.";
      notify({
        title: "BoneCast",
        // Deux avis distincts : la maj n'a pas pu s'écrire (il faut la poser à
        // la main), ou elle est écrite mais pas chargée — le backend n'a pas le
        // droit de redémarrer le loader, donc elle prendra effet au prochain
        // démarrage de Steam. Annoncer le second comme un échec serait faux.
        body,
        clickKey: `update:${notice.version}:${notice.reload ? "installed" : "failed"}`,
        onClick: () => {
          Navigation.CloseSideMenus();
          showModal(<ConfirmModal
            strTitle="BoneCast update"
            strDescription={body}
            bAlertDialog={!!notice.reload}
            strOKButtonText={notice.reload ? "OK" : "Open release"}
            onOK={notice.reload ? undefined : () => {
              const url = `https://github.com/Necrosiak/BoneCast/releases/tag/v${encodeURIComponent(notice.version)}`;
              (window as any).SteamClient?.URL?.ExecuteSteamURL?.("steam://openurl/" + url);
            }}
          />);
        },
      });
      return;
    }
    await new Promise((r) => setTimeout(r, UPDATE_POLL_MS));
  }
}

export default definePlugin(() => {
  reportFailedUpdate();
  // Langue du QAM → textes de l'overlay du chat (#14).
  call("set_ui_locale", currentLocale()).catch(() => {});
  routerHook.addRoute("/bonecast", BoneCastRoute);
  const removeMenu = patchMenu();
  // Mode streamer : un stream OU un enregistrement BoneCast est une source de
  // live — le toast finirait aussi dans le fichier enregistré.
  let alertInFlight = false;
  let lastShownAlertId = 0;
  const pollLive = async () => {
    try {
      const st: any = await call("get_stream_status");
      setLiveSource("bonecast", !!st?.streaming);
    } catch {}
    if (alertInFlight) return;
    alertInFlight = true;
    try {
      const alert: any = await call("get_stream_alert");
      if (!alert?.id) return;
      if (lastShownAlertId === alert.id || notify({
        title: "BoneCast",
        body: t("stream_stopped_alert", { p: platformName(alert.platform) }),
        urgent: true,
      })) {
        lastShownAlertId = alert.id;
        await call("ack_stream_alert", alert.id);
      }
    } catch (e) { console.error("[BoneCast] stream alert failed", e); }
    finally { alertInFlight = false; }
  };
  pollLive();
  const liveTimer = setInterval(pollLive, 5000);
  return {
    name: "BoneCast",
    title: <div className={staticClasses.Title}>BoneCast</div>,
    icon: <BoneCastIcon />,
    content: <Content />,
    onDismount() {
      disposeDropdownFocus();
      deferredExpanded.cancel();
      removeMenu();
      routerHook.removeRoute("/bonecast");
      expandedModal?.Close();
      expandedModal = null; openingExpanded = false;
      clearInterval(liveTimer);
      setLiveSource("bonecast", false);
      clearClickableNotifications("bonecast");
    },
  };
});
