import { useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { MEASURES, clock, cover, levels, names, valueText } from "../logic";
import { Dialog, Picture, Wait } from "./basics";
import Radar from "./Radar";
import { SpotifyLink } from "./SpotifyLink";
import { useWords } from "./words";

/** Everything about one song: how it sounds next to its album, its lyrics and three topics.
 *  song: { track, album }, and from an analysed list also { features, tags, around: { name, values } }. */
export default function SongPanel({ song, modal, onClose }) {
  const { t } = useTranslation();
  const { track, album = track.album, features, tags, around } = song;
  return (
    <Dialog title={track.name} modal={modal} onClose={onClose} className="side">
      <div className="song">
        <div className="from">
          <Picture src={cover(track) || cover(album)} size="big" />
          <div>
            <p className="by">{names(track.artists)}</p>
            {album?.id && <p><Link to={`/albums/${album.id}`}>{album.name}</Link></p>}
            <p className="facts">{[album?.release_date?.slice(0, 4), track.duration_ms && clock(track.duration_ms)].filter(Boolean).join(" · ")}</p>
          </div>
        </div>
        <p className="actions">
          <Link className="button" to={`/rate/track/${track.id}`}>{t("groups.rate")}</Link>
          <SpotifyLink item={track} />
        </p>
        {features && <TrackSound features={features} tags={tags} around={around} name={track.name} />}
        <Lyrics key={track.id} track={track} />
      </div>
    </Dialog>
  );
}

function TrackSound({ features, tags, around, name }) {
  const { t } = useTranslation();
  const { headline } = useWords();
  const [active, setActive] = useState();
  const [own, usual] = [levels(features), levels(around.values)];
  return (
    <section>
      <h3>{headline(features)}</h3>
      <p className="legend"><span className="sound-0"><i className="key" />{name}</span><span className="ghost"><i className="key" />{t("song.average", { name: around.name })}</span></p>
      <Radar sounds={[around.values, features]} looks={["ghost", "sound-0"]} active={active} setActive={setActive} label={t("sound.chartTwo", { name, other: around.name })} />
      <ul className="lines" onPointerLeave={() => setActive()}>
        {MEASURES.map(({ key }, i) => (
          <li key={key} className={active === key ? "active" : ""} onPointerEnter={() => setActive(key)}>
            <span>{t(`measure.${key}.name`)}</span>
            <span className="line sound-0"><i style={{ width: `${own[i] * 100}%` }} /><em style={{ left: `${usual[i] * 100}%` }} /></span>
            <b>{valueText(key, features[i])}</b>
          </li>
        ))}
      </ul>
      {tags?.length > 0 && <ul className="tags">{tags.map((tag) => <li key={tag}>{t([`tags.${tag}`, tag])}</li>)}</ul>}
    </section>
  );
}

function Lyrics({ track }) {
  const { t } = useTranslation();
  const lyrics = useGet(`/get_lyrics?${new URLSearchParams({ song: track.name, artist: track.artists[0].name, track_id: track.id })}`);
  return (
    <section>
      <h3>{t("song.lyrics")}</h3>
      {lyrics.data ? <><p className="lyrics">{lyrics.data.lyrics}</p><Topics track={track} lyrics={lyrics.data.lyrics} /></>
        : lyrics.error?.status === 404 ? <p className="lyrics">{t("song.noLyrics")}</p> : <Wait of={lyrics} />}
    </section>
  );
}

function Topics({ track, lyrics }) {
  const { t } = useTranslation();
  const saved = useGet(`/lyrics_topics/${track.id}`);
  const quota = useGet("/get_lyrics_quota");
  const [state, setState] = useState({}); // busy, topics, problem

  const ask = async () => {
    setState({ busy: true });
    try {
      setState({ topics: (await call("/analyze_lyrics", "POST", { lyrics, track_id: track.id })).topics });
    } catch (error) {
      setState({ problem: error.message });
      quota.retry();
    }
  };

  const topics = state.topics || saved.data?.topics;
  if (!saved.data && !saved.error) return null;
  const { requests_left: left, reset_seconds: seconds } = quota.data || {};
  return (
    <>
      <h3>{t("song.topics")}</h3>
      <div aria-live="polite">
        {topics?.length > 0 ? <ul className="tags">{topics.map((topic) => <li key={topic}>{topic}</li>)}</ul>
          : left === 0 ? <p>{t("song.wait", { hours: Math.floor(seconds / 3600), minutes: Math.floor((seconds % 3600) / 60) })}</p>
            : <p className="actions"><button className="main" onClick={ask} disabled={state.busy}>{t(state.busy ? "song.asking" : "song.ask")}</button>{left > 0 && <small>{t("song.left", { count: left })}</small>}</p>}
        {state.problem && <p className="problem">{state.problem}</p>}
      </div>
    </>
  );
}
