import { useLayoutEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { MEASURES, clock, cover, levels, names } from "../logic";
import { Dialog, Picture, Wait } from "./basics";
import Radar from "./Radar";
import { SpotifyLink } from "./SpotifyLink";
import { useWords } from "./words";

/** Everything about one song: how it sounds, its lyrics and three topics. Or about one episode of a podcast.
 *  song: { track, album }, and from an analysed list also { features, tags, around: { name, values } }, or { episode }.
 *  onShown: the panel has taken its place, and the page beside it has become narrower. */
export default function SongPanel({ song, modal, onShown, onClose }) {
  useLayoutEffect(onShown, [onShown]);
  return song.episode ? <Episode episode={song.episode} modal={modal} onClose={onClose} /> : <Song song={song} modal={modal} onClose={onClose} />;
}

function Episode({ episode, modal, onClose }) {
  const { t } = useTranslation();
  const { day } = useWords();
  return (
    <Dialog title={episode.name} modal={modal} onClose={onClose} className="side">
      <div className="song">
        <div className="from">
          <Picture src={cover(episode)} size="big" />
          <div>
            <p className="by">{episode.show?.name}</p>
            <p className="facts">{[day(episode.release_date), episode.duration_ms && clock(episode.duration_ms)].filter(Boolean).join(" · ")}</p>
          </div>
        </div>
        <p className="actions">
          {episode.show && <Link className="button" replace={modal} to={`/podcasts/${episode.show.id}`}>{t("podcast.all")}</Link>}
          <SpotifyLink item={episode} />
        </p>
        <p>{episode.description}</p>
      </div>
    </Dialog>
  );
}

function Song({ song, modal, onClose }) {
  const { t, i18n } = useTranslation();
  const { track, album = track.album, around } = song;
  const saved = useGet(!song.features && `/track_sound/${track.id}`);
  const { features, tags } = song.features ? song : saved.data || {};
  return (
    <Dialog title={track.name} modal={modal} onClose={onClose} className="side">
      <div className="song">
        <div className="from">
          <Picture src={cover(track) || cover(album)} size="big" />
          <div>
            <p className="by">{names(track.artists)}</p>
            {album?.id && <p><Link replace={modal} to={`/albums/${album.id}`}>{album.name}</Link></p>}
            <p className="facts">{[album?.release_date?.slice(0, 4), track.duration_ms && clock(track.duration_ms)].filter(Boolean).join(" · ")}</p>
          </div>
        </div>
        {track.recording && <Recording file={track.recording} name={track.name} />}
        {track.because && <p className="note">{t("new.because", { name: track.because })}</p>}
        <p className="actions">
          <Link className="button" replace={modal} to={`/rate/track/${track.id}`}>{t("groups.rate")}</Link>
          <SpotifyLink item={track} />
        </p>
        {features ? <TrackSound features={features} tags={tags} around={around} name={track.name} />
          : saved.error?.status === 404 ? (
            <section>
              <h3>{t("sound.title")}</h3>
              <p className="lead">{t("song.noSound")}</p>
              {album?.id && <p className="actions"><Link className="button" replace={modal} to={`/albums/${album.id}`}>{t("song.toAlbum")}</Link></p>}
            </section>
          ) : <Wait of={saved} lines={6} />}
        <Lyrics key={`${track.id} ${i18n.language}`} track={track} language={i18n.language} />
      </div>
    </Dialog>
  );
}

/** The songs of the demo that have real sound. */
function Recording({ file, name }) {
  const { t } = useTranslation();
  return (
    <div className="recording">
      <audio controls preload="metadata" src={`${import.meta.env.BASE_URL}sound/${file}`} aria-label={t("song.play", { name })} />
      <p>{t("song.real")} {t(`song.tempo.${file.replace(".mp3", "")}`, "")}</p>
    </div>
  );
}

/** around: the average of the album or the playlist from which the song was opened. Elsewhere there is nothing to compare with. */
function TrackSound({ features, tags, around, name }) {
  const { t } = useTranslation();
  const { headline, value } = useWords();
  const [active, setActive] = useState();
  const [own, usual] = [levels(features), around && levels(around.values)];
  return (
    <section>
      <h3>{headline(features)}</h3>
      {around && <p className="legend"><span className="sound-0"><i className="key" />{name}</span><span className="ghost"><i className="key" />{t("song.average", { name: around.name })}</span></p>}
      <Radar sounds={around ? [around.values, features] : [features]} looks={around ? ["ghost", "sound-0"] : ["sound-0"]} active={active} setActive={setActive}
        label={around ? t("sound.chartTwo", { name, other: around.name }) : t("sound.chart", { name })} />
      <ul className="lines" onPointerLeave={() => setActive()}>
        {MEASURES.map(({ key }, i) => (
          <li key={key} className={active === key ? "active" : ""} onPointerEnter={() => setActive(key)}>
            <span>{t(`measure.${key}.name`)}</span>
            <span className="line sound-0"><i style={{ width: `${own[i] * 100}%` }} />{usual && <em style={{ left: `${usual[i] * 100}%` }} />}</span>
            <b>{value(key, features[i])}</b>
          </li>
        ))}
      </ul>
      {tags?.length > 0 && <ul className="tags">{tags.map((tag) => <li key={tag}>{t([`tags.${tag}`, tag])}</li>)}</ul>}
    </section>
  );
}

function Lyrics({ track, language }) {
  const { t } = useTranslation();
  const lyrics = useGet(`/get_lyrics?${new URLSearchParams({ song: track.name, artist: track.artists[0].name, track_id: track.id })}`);
  return (
    <section>
      <h3>{t("song.lyrics")}</h3>
      {lyrics.data ? <><p className="lyrics">{lyrics.data.lyrics}</p><Topics track={track} lyrics={lyrics.data.lyrics} language={language} /></>
        : lyrics.error?.status === 404 ? <p className="lyrics">{t("song.noLyrics")}</p> : <Wait of={lyrics} />}
    </section>
  );
}

function Topics({ track, lyrics, language }) {
  const { t } = useTranslation();
  const saved = useGet(`/lyrics_topics/${track.id}?language=${language}`);
  const quota = useGet("/get_lyrics_quota");
  const [state, setState] = useState({}); // busy, topics, problem

  const ask = async () => {
    setState({ busy: true });
    try {
      setState({ topics: (await call("/analyze_lyrics", "POST", { lyrics, language, track_id: track.id })).topics });
    } catch (error) {
      setState({ problem: error.status !== 429 }); // after the tenth song the line about the limit says it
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
        {state.problem && <p className="problem">{t("song.noTopics")}</p>}
      </div>
    </>
  );
}
