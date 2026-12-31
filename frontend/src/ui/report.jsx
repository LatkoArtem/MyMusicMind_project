import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { MEASURES, alike, levels, valueText } from "../logic";
import { Wait } from "./basics";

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

/** Why there is no chart yet: the tracks are being measured, none could be measured, or the answer failed. */
export function Listening({ of }) {
  const { t } = useTranslation();
  const failed = of.map((sound) => sound.report).find((answer) => answer.error);
  if (failed) return failed.error.status === 400 ? <p className="lead">{t("sound.noSound")}</p> : <Wait of={failed} />;
  return <div className="listening" role="status"><h2>{t("sound.listening")}</h2><p className="lead">{t("sound.listeningText")}</p><i className="bone" /><i className="bone" /></div>;
}

/** In words and on a line: how alike the tracks are. The scale is narrow, so the line starts at 75%:
 *  the two least similar songs of the demo get as much. */
export function Alike({ report, look = "sound-0", name }) {
  const { t } = useTranslation();
  const { consistency_score: score, track_features: tracks } = report;
  return (
    <div className={`alike ${look}`}>
      <p>{name && <small><i className="key" />{name}</small>}<b>{tracks.length < 2 ? t("sound.one") : t(`sound.alike.${alike(score)}`)}</b></p>
      {tracks.length > 1 && (
        <p className="scale">
          <small>{t("sound.apart")}</small>
          <span className="rail"><i style={{ left: `${Math.min(Math.max((score - 0.75) * 400, 0), 100)}%` }} /></span>
          <small>{t("sound.near")}</small>
          <b>{Math.round(score * 100)}%</b>
        </p>
      )}
    </div>
  );
}

export function AboutScore() {
  const { t } = useTranslation();
  return <details className="more"><summary>{t("sound.scoreWhat")}</summary><p>{t("sound.scoreText")}</p></details>;
}

/** The nine measures as a list. A measure under the pointer or the finger is explained below. */
export function Measures({ values, active, setActive }) {
  const { t } = useTranslation();
  return (
    <div>
      <ul className="measures" onPointerLeave={() => setActive()}>
        {MEASURES.map(({ key }, i) => (
          <li key={key}>
            <button className={active === key ? "active" : ""} aria-expanded={active === key} onClick={() => setActive(key)} onPointerEnter={() => setActive(key)} onFocus={() => setActive(key)}>
              <span>{t(`measure.${key}.name`)}</span>
              <span className="line sound-0"><i style={{ width: `${levels(values)[i] * 100}%` }} /></span>
              <b>{valueText(key, values[i])}</b>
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

