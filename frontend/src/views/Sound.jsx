import { useContext, useState } from "react";
import { Link, Navigate, useParams, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Empty, Page, Picture, Wait } from "../ui/basics";
import { Shared } from "../ui/context";
import Hero from "../ui/Hero";
import Radar from "../ui/Radar";
import { AboutScore, Alike, Listening, Measures, isAddress, useSound } from "../ui/report";
import { SpotifyLink } from "../ui/SpotifyLink";
import TrackMap from "../ui/TrackMap";
import { capital, useWords } from "../ui/words";
import { MEASURES, clock, cover, groups, levels, names, spread } from "../logic";

/** The main page. It opens the first album of the library, or the one from the address. */
export default function Sound({ type }) {
  const { t } = useTranslation();
  const { id } = useParams();
  const [query] = useSearchParams();
  const { lists: { albums, playlists }, song: opened, open } = useContext(Shared);
  const [first, second] = [albums.data?.items[0], playlists.data?.items[0]];
  const sound = useSound(id ? `${type}/${id}` : first ? `albums/${first.id}` : albums.data && second && `playlists/${second.id}`);
  const { address, item, report, songs } = sound;
  const recorded = albums.data?.items.find((album) => album.tracks?.items?.some((song) => song.recording)); // only the demo has one

  if (isAddress(query.get("with"))) return <Navigate replace to={`/compare?a=${address}&b=${query.get("with")}`} />; // addresses of the earlier version
  if (!address) {
    const broken = [albums, playlists].find((list) => list.error);
    if (broken) return <Page title={t("nav.sound")}><Wait of={broken} /></Page>;
    if (albums.data && playlists.data) return <Page title={t("nav.sound")}><Empty>{t("sound.empty")}</Empty></Page>;
  }
  if (sound.details.error) return <Page title={t("nav.sound")}><Wait of={sound.details} /></Page>;

  const heard = new Map((report.data?.track_features || []).map((track) => [track.track_id, track]));
  const found = report.data ? groups(report.data.track_features) : [];
  const show = (trackId) => {
    const track = heard.get(trackId);
    const song = songs.get(trackId);
    if (!song) return;
    open({ track: song, album: sound.type === "albums" ? item : song.album, ...(track && { features: track.features, tags: track.tags, around: { name: item.name, values: report.data.feature_vector } }) });
  };
  return (
    <div className="page">
      <Hero src={cover(item, true)} kind={item ? t(`library.one.${sound.type}`) : ""} name={item?.name}>
        <Facts sound={sound} />
        {!id && <p className="lead">{t("sound.lead")} {recorded && <Link to={`/albums/${recorded.id}`}>{t("sound.listen")}</Link>}</p>}
        {[...songs.values()].some((song) => song.recording) && <p className="lead">{t("sound.real")}</p>}
        <p className="actions">
          <Link className="button main" to={address ? `/compare?a=${address}` : "/compare"}>{t("sound.compare")}</Link>
          {sound.type === "albums" && item && <Link className="button" to={`/rate/album/${item.id}`}>{t("groups.rateAlbum")}</Link>}
          {item && <SpotifyLink item={item} />}
        </p>
      </Hero>
      <Overview sound={sound} />
      <Tracks sound={sound} heard={heard} found={found} chosen={opened?.track?.id} show={show} />
      {found.length > 0 && <Groups found={found} chosen={opened?.track?.id} show={show} />}
    </div>
  );
}

function Facts({ sound: { item, type, songs } }) {
  const { t } = useTranslation();
  if (!item) return <i className="bone" />;
  const count = songs.size || item.total_tracks || item.tracks?.total;
  const minutes = Math.round([...songs.values()].reduce((sum, song) => sum + (song.duration_ms || 0), 0) / 60000);
  const rest = [type === "albums" && item.release_date?.slice(0, 4), count && t("tracksCount", { count }), minutes > 0 && t("sound.minutes", { count: minutes })];
  return (
    <>
      {item.description && <p>{item.description}</p>}
      <p className="facts">
        {type === "albums" && item.artists?.map((artist) => (
          <Link key={artist.id} to={`/artists/${artist.id}`}>{cover(artist) && <Picture src={cover(artist)} artist size="tiny" />}{artist.name}</Link>
        ))}
        <span>{rest.filter(Boolean).join(" · ")}</span>
      </p>
    </>
  );
}

function Overview({ sound }) {
  const { t } = useTranslation();
  const { list, headline, rest } = useWords();
  const [active, setActive] = useState();
  const report = sound.report.data;
  const name = sound.item?.name || "";
  const differ = report ? spread(report.track_features) : [];
  return (
    <section className="overview">
      <Radar sounds={report ? [report.feature_vector] : []} active={active} setActive={setActive} label={t("sound.chart", { name })} />
      {!report ? <Listening of={[sound]} /> : (
        <div className="words">
          <div>
            <p className="kind">{t("sound.title")}</p>
            <h2 className="big">{headline(report.feature_vector)}</h2>
            <p className="lead">{rest(report.feature_vector, report.consistency_score)}</p>
          </div>
          <div>
            <Alike report={report} />
            {report.track_features.length > 1 && <p className="lead">{differ.length ? `${t("sound.differ")} ${list(differ.map((key) => t(`measure.${key}.in`)))}.` : t("sound.even")}</p>}
            {report.track_features.length > 1 && <AboutScore of={[[name, report]]} />}
          </div>
          <Measures values={report.feature_vector} active={active} setActive={setActive} />
        </div>
      )}
    </section>
  );
}

/** The tracks in their own order, with the three measures in which they differ most and the group by sound. */
function Tracks({ sound, heard, found, chosen, show }) {
  const { t } = useTranslation();
  const { songs, report, tracks, type } = sound;
  if (tracks.error) return <Wait of={tracks} />;
  const shown = report.data ? [...new Set([...spread(report.data.track_features), "energy", "acousticness", "valence"])].slice(0, 3) : [];
  const groupOf = new Map(found.flatMap((group, n) => group.tracks.map((track) => [track.track_id, n])));
  return (
    <section>
      <div className="heading"><h2>{t("tracks.title")}</h2>{shown.length > 0 && <p>{t("tracks.lead")}</p>}</div>
      {!songs.size ? <Wait of={{}} lines={8} /> : (
        <table className="tracks">
          <thead>
            <tr>
              <th className="number">#</th><th>{t("tracks.name")}</th>
              {shown.map((key) => <th key={key} className="level">{t(`measure.${key}.name`)}</th>)}
              <th className="kin">{t("tracks.group")}</th><th className="time">{t("tracks.time")}</th>
            </tr>
          </thead>
          <tbody>
            {[...songs.values()].map((song, i) => {
              const track = heard.get(song.id);
              const n = groupOf.get(song.id);
              return (
                <tr key={song.id} className={song.id === chosen ? "chosen" : ""}>
                  <td className="number">{i + 1}</td>
                  <td>
                    <button aria-pressed={song.id === chosen} onClick={() => show(song.id)}>{song.name}</button>
                    <small>{type === "playlists" && <span>{names(song.artists)}</span>}{track && <span className="short"><GroupName n={n} /></span>}</small>
                  </td>
                  {shown.map((key) => <Level key={key} name={key} track={track} />)}
                  <td className="kin">{track && <GroupName n={n} />}</td>
                  <td className="time">{song.duration_ms > 0 && clock(song.duration_ms)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {report.data && heard.size < songs.size && <p className="lead">{t("sound.heard", { heard: heard.size, total: songs.size })} {type === "playlists" && songs.size > 50 && t("sound.limit")}</p>}
    </section>
  );
}

function Level({ name, track }) {
  const { value } = useWords();
  const i = MEASURES.findIndex(({ key }) => key === name);
  return <td className="level">{track && <><span className="line"><i style={{ width: `${levels(track.features)[i] * 100}%` }} /></span><span>{value(name, track.features[i])}</span></>}</td>;
}

const look = (n) => `group-${Math.min(n, 3)}`;

/** In the row of a track the group has only its number: what most of the group is like may be untrue for this track. */
function GroupName({ n }) {
  const { t } = useTranslation();
  return <span className={`badge ${look(n)}`}><i aria-hidden="true">{n + 1}</i>{t("groups.group", { n: n + 1 })}</span>;
}

function Groups({ found, chosen, show }) {
  const { t } = useTranslation();
  const tag = (name) => t([`tags.${name}`, name]);
  return (
    <section>
      <div className="heading"><h2>{t("groups.title")}</h2><p>{t("groups.lead", { count: found.length })} {t("groups.most")}</p></div>
      <div className="groups">
        <TrackMap chosen={chosen} onChoose={(track) => show(track.track_id)}
          points={found.flatMap(({ tracks }, n) => tracks.map((track) => ({ track, look: look(n), text: n + 1 })))} />
        <div>
          {found.map((group, n) => (
            <div key={n} className={`group ${look(n)}`}>
              <h3><i>{n + 1}</i>{group.name ? (group.tracks.length > 1 ? t("groups.mostly", { tag: tag(group.name) }) : capital(tag(group.name))) : t("groups.group", { n: n + 1 })}<small>{t("tracksCount", { count: group.tracks.length })}</small></h3>
              <p>{capital(group.tags.filter((name) => name !== group.name).map(tag).join(", ")) || (!group.name && t("groups.noTags"))}</p>
              <Names tracks={group.tracks} chosen={chosen} show={show} />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export const Names = ({ tracks, chosen, show }) => (
  <ul className="names">
    {tracks.map((track) => <li key={track.track_id}><button aria-pressed={track.track_id === chosen} onClick={() => show(track.track_id)}>{track.track_name}</button></li>)}
  </ul>
);
