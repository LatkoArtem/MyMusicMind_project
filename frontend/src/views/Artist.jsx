import { Link, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { Page, Picture, Shelf, Tile, Wait } from "../ui/basics";
import Hero from "../ui/Hero";
import SongRows from "../ui/SongRows";
import { SpotifyLink } from "../ui/SpotifyLink";
import { useWords } from "../ui/words";
import { cover } from "../logic";

export default function Artist() {
  const { t, i18n } = useTranslation();
  const { day } = useWords();
  const { id } = useParams();
  const artist = useGet(`/artists/${id}`);
  const name = artist.data && encodeURIComponent(artist.data.name);
  const info = useGet(`/artist_info/id/${id}`);
  const songs = useGet(`/artists/${id}/top-tracks`);
  const latest = useGet(name && `/artist_latest_release/${name}`);
  const similar = useGet(name && `/similar_artists/${name}`);
  const years = useGet(name && `/genre_evolution/${name}`);
  if (artist.error) return <Page title={t("artist.kindName")}><Wait of={artist} /></Page>;

  const { followers, popularity, genres } = artist.data || {};
  /** 404 means that the service has nothing about the artist, not that the page is broken. */
  const part = (answer, none, show) => (answer.data ? show(answer.data) : answer.error?.status === 404 ? <p className="none">{t(none)}</p> : <Wait of={answer} />);
  return (
    <div className="page">
      <Hero src={cover(artist.data, true)} artist kind={t("artist.kindName")} name={artist.data?.name}>
        {artist.data && (
          <p className="facts">{[genres?.join(", "), followers && t("library.followers", { number: followers.total.toLocaleString(i18n.language) }), popularity != null && t("artist.popularity", { number: popularity })].filter(Boolean).join(" · ")}</p>
        )}
        {artist.data && <p className="actions"><SpotifyLink item={artist.data} /></p>}
      </Hero>
      <div className="columns">
        <section>
          <h2>{t("artist.top")}</h2>
          {part(songs, "nothing", ({ tracks }) => <SongRows songs={tracks} numbered under={(song) => song.album?.name} />)}
        </section>
        <div>
          <section>
            <h2>{t("artist.latest")}</h2>
            {part(latest, "artist.noLatest", (release) => (
              <div className="release">
                <Link to={`/albums/${release.id}`}>
                  <Picture src={release.image} size="big" />
                  <span><small>{t([`artist.kind.${release.release_type}`, release.release_type])}, <span className="date">{day(release.release_date)}</span></small><b>{release.name}</b><small>{t("artist.open")}</small></span>
                </Link>
                <SpotifyLink item={release} />
              </div>
            ))}
          </section>
          <section>
            <h2>{t("artist.bio")}</h2>
            {part(info, "artist.noBio", ({ bio }) => <p className="bio">{bio || t("artist.noBio")}</p>)}
          </section>
        </div>
      </div>
      <section>
        <div className="heading"><h2>{t("artist.genres")}</h2><p>{t("artist.genresText")}</p></div>
        {part(years, "artist.noGenres", (data) => <Years data={data} />)}
      </section>
      {similar.data ? (
        <Shelf title={t("artist.similar")}>{similar.data.map((one) => <Tile key={one.id} src={one.image} artist name={one.name} to={`/artists/${one.id}`} />)}</Shelf>
      ) : <section><h2>{t("artist.similar")}</h2>{part(similar, "artist.noSimilar")}</section>}
    </div>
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
          <span className="line sound-0"><i style={{ width: `${(totalTracks / most) * 100}%` }} /></span>
          <span>{t("tracksCount", { count: totalTracks })}</span>
          <small>{Object.entries(genres).sort((a, b) => b[1] - a[1]).map(([genre, count]) => `${genre} ${count}`).join(", ")}</small>
        </li>
      ))}
    </ul>
  );
}
