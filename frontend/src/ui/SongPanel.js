import { useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { clock, cover, names } from "../logic";
import { Dialog, Picture, Wait } from "./basics";

/** Everything about one song: where it is from, its lyrics and three topics. */
export default function SongPanel({ track, album = track.album, onClose }) {
  const { t } = useTranslation();
  const about = new URLSearchParams({ song: track.name, artist: track.artists[0].name, track_id: track.id });
  const lyrics = useGet(`/get_lyrics?${about}`);
  return (
    <Dialog title={track.name} onClose={onClose} className="side">
      <div className="song">
        <Picture src={cover(track) || cover({ album })} large />
        <p className="lead">{names(track.artists)}</p>
        <dl>
          {album?.name && <><dt>{t("song.album")}</dt><dd>{album.name}</dd></>}
          {album?.release_date && <><dt>{t("song.released")}</dt><dd className="date">{album.release_date}</dd></>}
          {track.duration_ms && <><dt>{t("song.duration")}</dt><dd>{clock(track.duration_ms)}</dd></>}
        </dl>
        <p className="actions">
          <Link className="button" to={`/rate/track/${track.id}`}>{t("groups.rate")}</Link>
          <SpotifyLink item={track} />
        </p>
        <h3>{t("song.lyrics")}</h3>
        {lyrics.data ? <><p className="lyrics">{lyrics.data.lyrics}</p><Topics track={track} lyrics={lyrics.data.lyrics} /></>
          : lyrics.error?.status === 404 ? <p>{t("song.noLyrics")}</p> : <Wait of={lyrics} />}
      </div>
    </Dialog>
  );
}

export function SpotifyLink({ item }) {
  const { t } = useTranslation();
  const url = item.external_urls?.spotify || item.spotify_url;
  return url ? <a className="button" href={url} target="_blank" rel="noopener noreferrer">{t("spotify")}</a> : null;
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
