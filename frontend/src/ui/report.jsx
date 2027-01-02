import { useContext, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { ALIKE, MEASURES, alike, levels } from "../logic";
import { Wait } from "./basics";
import { Shared } from "./context";
import { useWords } from "./words";

const ANALYSIS = { albums: "analyze_album", playlists: "analyze_playlist" };

/** An album or a playlist by its address "albums/<id>": what it is, its tracks and its analysis. */
export function useSound(address) {
  const [type, id] = address?.split("/") || [];
  const details = useGet(address && `/${address}`);
  const tracks = useGet(address && `/${address}/tracks`);
  const report = useGet(address && `/${ANALYSIS[type]}/${id}`);
  const list = (tracks.data?.items || []).map((item) => (type === "playlists" ? item.track : item)).filter(Boolean);
  return { address, type, id, details, tracks, report, item: details.data, songs: new Map(list.map((song) => [song.id, song])) };
}

export const isAddress = (text) => /^(albums|playlists)\/[^/]+$/.test(text);

/** Why there is no chart yet: the tracks are being measured, none could be measured, or the answer failed.
 *  A saved answer comes at once, so the words about measuring wait a little. The demo never measures. */
export function Listening({ of }) {
  const { t } = useTranslation();
  const { demo } = useContext(Shared);
  const [long, setLong] = useState(false);
  const asked = of.every((sound) => sound.address);
  useEffect(() => {
    if (!asked) return undefined;
    const timer = setTimeout(() => setLong(true), 1500);
    return () => clearTimeout(timer);
  }, [asked]);
  const failed = of.map((sound) => sound.report).find((answer) => answer.error);
  if (failed) return failed.error.status === 400 ? <p className="lead">{t("sound.noSound")}</p> : <Wait of={failed} />;
  if (demo !== false || !long) return <Wait of={{}} lines={6} />;
  return <div className="listening" role="status"><h2>{t("sound.listening")}</h2><p className="lead">{t("sound.listeningText")}</p><i className="bone" /><i className="bone" /></div>;
}

/** How alike the tracks are, in words and as one of four steps. The number itself is in AboutScore: its scale is narrow,
 *  and 86% next to the words "very different" looks like a mistake. */
export function Alike({ report, look = "sound-0", name }) {
  const { t } = useTranslation();
  const { consistency_score: score, track_features: tracks } = report;
  return (
    <div className={`alike ${look}`}>
      <p>{name && <small><i className="key" />{name}</small>}<b>{tracks.length < 2 ? t("sound.one") : t(`sound.alike.${alike(score)}`)}</b></p>
      {tracks.length > 1 && (
        <p className="scale" aria-hidden="true">
          {ALIKE.map(([step]) => <i key={step} className={step === alike(score) ? "on" : ""} />)}
          <small>{t("sound.apart")}</small><small>{t("sound.near")}</small>
        </p>
      )}
    </div>
  );
}

/** of: [name, analysis] of every sound on the page. */
export function AboutScore({ of }) {
  const { t } = useTranslation();
  const { value } = useWords();
  return (
    <details className="more">
      <summary>{t("sound.scoreWhat")}</summary>
      <p>{t("sound.scoreText")}</p>
      <ul>{of.map(([name, { consistency_score: score }]) => <li key={name}>{name}: <b>{value("score", score)}</b></li>)}</ul>
    </details>
  );
}

/** The nine measures as a list. A measure under the pointer or the finger is explained below. */
export function Measures({ values, active, setActive }) {
  const { t } = useTranslation();
  const { value } = useWords();
  return (
    <div>
      <ul className="measures" onPointerLeave={() => setActive()}>
        {MEASURES.map(({ key }, i) => (
          <li key={key}>
            <button className={active === key ? "active" : ""} aria-expanded={active === key} onClick={() => setActive(key)} onPointerEnter={() => setActive(key)} onFocus={() => setActive(key)}>
              <span>{t(`measure.${key}.name`)}</span>
              <span className="line sound-0"><i style={{ width: `${levels(values)[i] * 100}%` }} /></span>
              <b>{value(key, values[i])}</b>
            </button>
          </li>
        ))}
      </ul>
      <Explain measure={active} />
    </div>
  );
}

export function Explain({ measure }) {
  const { t } = useTranslation();
  return (
    <p className="explain" aria-live="polite">
      {measure ? <><b>{t(`measure.${measure}.name`)}.</b> {t(`measure.${measure}.about`)} <small>{t("sound.inService", { key: measure })}</small></> : t("sound.hint")}
    </p>
  );
}

