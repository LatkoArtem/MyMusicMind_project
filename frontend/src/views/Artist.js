import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { Icon, Page, Picture, Wait } from "../ui/basics";
import SongPanel, { SpotifyLink } from "../ui/SongPanel";
import { cover, names } from "../logic";

export default function Artist() {
  const { t, i18n } = useTranslation();
  const { id } = useParams();
  const artist = useGet(`/artists/${id}`);
  const name = artist.data && encodeURIComponent(artist.data.name);
  const info = useGet(`/artist_info/id/${id}`);
  const songs = useGet(`/artists/${id}/top-tracks`);
  const latest = useGet(name && `/artist_latest_release/${name}`);
  const similar = useGet(name && `/similar_artists/${name}`);
  const years = useGet(name && `/genre_evolution/${name}`);
  const [open, setOpen] = useState();
  if (!artist.data) return <Wait of={artist} />;

  const { followers, popularity, genres } = artist.data;
  /** 404 means that the service has nothing about the artist, not that the page is broken. */
  const part = (answer, none, show) => (answer.data ? show(answer.data) : answer.error?.status === 404 ? <p>{t(none)}</p> : <Wait of={answer} />);
  return (
    <Page title={artist.data.name} back={<Link className="back" to="/library/artists"><Icon name="back" />{t("artist.back")}</Link>}
      lead={[genres?.join(", "), followers && t("library.followers", { number: followers.total.toLocaleString(i18n.language) })].filter(Boolean).join(" · ")}>
      <section className="about-artist">
        <Picture src={cover(artist.data)} artist large />
        <div>
          {part(info, "artist.noBio", ({ bio }) => <p className="bio">{bio || t("artist.noBio")}</p>)}
          {popularity != null && <p>{t("artist.popularity", { number: popularity })}</p>}
          <p className="actions"><SpotifyLink item={artist.data} /></p>
        </div>
      </section>
      <div className="columns">
        <section>
          <h2>{t("artist.top")}</h2>
          {part(songs, "nothing", ({ tracks }) => <SongRows songs={tracks} onOpen={setOpen} under={(song) => song.album?.name} />)}
        </section>
        <div>
          <section>
            <h2>{t("artist.latest")}</h2>
            {part(latest, "artist.noLatest", (release) => (
              <div className="release"><Picture src={release.image} />
                <span><b>{release.name}</b><small>{t([`artist.kind.${release.release_type}`, release.release_type])}, <span className="date">{release.release_date}</span></small></span>
                <SpotifyLink item={release} /></div>
            ))}
          </section>
          <section>
            <h2>{t("artist.genres")}</h2>
            <p>{t("artist.genresText")}</p>
            {part(years, "artist.noGenres", (data) => <Years data={data} />)}
          </section>
        </div>
      </div>
      <section>
        <h2>{t("artist.similar")}</h2>
        {part(similar, "artist.noSimilar", (artists) => (
          <ul className="tiles">
            {artists.map((one) => <li key={one.id}><Link to={`/artists/${one.id}`}><Picture src={one.image} artist /><span><b>{one.name}</b></span></Link></li>)}
          </ul>
        ))}
      </section>
      {open && <SongPanel track={open} onClose={() => setOpen()} />}
    </Page>
  );
}

function Years({ data }) {
  const { t } = useTranslation();
  const most = Math.max(...Object.values(data).map((year) => year.totalTracks));
  return (
    <ul className="years">
      {Object.entries(data).map(([year, { totalTracks, genres }]) => (
        <li key={year}>
          <b>{year}</b>
          <span className="bars"><i className="sound-0" style={{ width: `${(totalTracks / most) * 100}%` }} /></span>
          <span className="value">{t("tracksCount", { count: totalTracks })}</span>
          <small>{Object.entries(genres).sort((a, b) => b[1] - a[1]).map(([genre, count]) => `${genre} ${count}`).join(", ")}</small>
        </li>
      ))}
    </ul>
  );
}

export function SongRows({ songs, onOpen, numbered, under = (song) => names(song.artists) }) {
  return (
    <ol className="rows">
      {songs.map((song, i) => (
        <li key={song.id}>
          <button onClick={() => onOpen(song)}>
            {numbered && <i className="rank">{i + 1}</i>}
            <Picture src={cover(song)} />
            <span><b>{song.name}</b><small>{under(song)}</small></span>
          </button>
        </li>
      ))}
    </ol>
  );
}
