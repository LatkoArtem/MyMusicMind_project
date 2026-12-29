import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { Icon, Page, Picture, Wait } from "../ui/basics";
import PickDialog from "../ui/PickDialog";
import Radar from "../ui/Radar";
import SongPanel from "../ui/SongPanel";
import TrackMap from "../ui/TrackMap";
import { MEASURES, alike, clock, cover, differences, groups, levels, names, spread, valueText } from "../logic";

const ANALYSIS = { albums: "analyze_album", playlists: "analyze_playlist" };

/** An album or a playlist by its address "albums/<id>": what it is, its tracks and its analysis. */
function useSound(address) {
  const [type, id] = address?.split("/") || [];
  const details = useGet(address && `/${address}`);
  const tracks = useGet(address && `/${address}/tracks`);
  const report = useGet(address && `/${ANALYSIS[type]}/${id}`);
  const list = (tracks.data?.items || []).map((item) => (type === "playlists" ? item.track : item)).filter(Boolean);
  return { address, type, details, tracks, report, item: details.data, songs: new Map(list.map((song) => [song.id, song])) };
}

/** The main page. It opens the first album of the library, or the one from the address. ?with= is the second one on the chart. */
export default function Sound({ type, demo }) {
  const { t } = useTranslation();
  const { id } = useParams();
  const [query, setQuery] = useSearchParams();
  const navigate = useNavigate();
  const albums = useGet("/albums"), playlists = useGet("/playlists");
  const [picking, setPicking] = useState(); // "first" or "second"

  const lists = { albums: albums.data?.items || [], playlists: playlists.data?.items || [] };
  const start = lists.albums[0] ? `albums/${lists.albums[0].id}` : albums.data && lists.playlists[0] && `playlists/${lists.playlists[0].id}`;
  const first = useSound(id ? `${type}/${id}` : start);
  const withParam = query.get("with");
  const second = useSound(/^(albums|playlists)\/[^/]+$/.test(withParam) && withParam !== first.address ? withParam : undefined);

  const pick = (address) => {
    setPicking();
    if (picking === "second") setQuery({ with: address });
    else navigate(`/${address}${second.address && second.address !== address ? `?with=${second.address}` : ""}`);
  };

  const broken = [albums, playlists].find((list) => list.error);
  return (
    <Page className="sound" title={id && first.item ? first.item.name : t("sound.title")}
      lead={demo ? <>{t("demo.note")} <Link to="/about">{t("demo.more")}</Link></> : t("sound.lead")}>
      {!first.address ? (broken ? <Wait of={broken} /> : albums.data && playlists.data ? <p className="wait">{t("sound.empty")}</p> : <Wait of={{}} />) : (
        <>
          <div className="picks">
            <Pick sound={first} look="sound-0" label={t("sound.pickFirst")} onPick={() => setPicking("first")} />
            {second.address
              ? <Pick sound={second} look="sound-1" label={t("sound.pickSecond")} onPick={() => setPicking("second")} onRemove={() => setQuery({})} />
              : <button className="pick add" onClick={() => setPicking("second")}><Icon name="plus" /><span><small>{t("sound.pickSecond")}</small><b>{t("sound.add")}</b></span></button>}
          </div>
          <Report key={`${first.address} ${second.address}`} first={first} second={second.address && second} />
        </>
      )}
      {picking && (
        <PickDialog title={t(picking === "second" ? "sound.pickSecond" : "sound.pickFirst")} lists={lists}
          without={picking === "second" ? first.address : undefined} onPick={pick} onClose={() => setPicking()} />
      )}
    </Page>
  );
}

function Pick({ sound, look, label, onPick, onRemove }) {
  const { t } = useTranslation();
  const { item, type, details } = sound;
  return (
    <div className={`pick ${look}`}>
      <button onClick={onPick}>
        <Picture src={cover(item)} />
        <span>
          <small><i className="key" />{label}</small>
          <b>{item?.name || t(details.error ? "failed" : "loading")}</b>
          <small>{item && (type === "albums" ? `${names(item.artists)}, ${item.release_date?.slice(0, 4)}` : t("sound.playlist"))}</small>
        </span>
        <Icon name="down" />
      </button>
      {onRemove && <button className="plain" onClick={onRemove} aria-label={t("sound.remove")}><Icon name="close" /></button>}
    </div>
  );
}

function Report({ first, second }) {
  const { t } = useTranslation();
  const [active, setActive] = useState();
  const [chosen, setChosen] = useState(); // id of the track that is on the chart instead of the second album
  const [open, setOpen] = useState(); // the song in the side panel

  const all = [first, second].filter(Boolean);
  const failed = all.flatMap((sound) => [sound.report, sound.details]).find((answer) => answer.error);
  if (failed) return failed.error.status === 400 ? <p className="wait">{t("sound.noSound")}</p> : <Wait of={failed} />;
  if (all.some((sound) => !sound.report.data || !sound.item)) {
    return <Wait of={{}}><b>{t("sound.listening")}</b><br />{t("sound.listeningText")}</Wait>;
  }

  const [one, two] = all.map((sound) => sound.report.data);
  const every = all.flatMap((sound, n) => sound.report.data.track_features.map((track) => ({ track, look: `sound-${n}`, song: sound.songs.get(track.track_id), album: sound })));
  const track = every.find((entry) => entry.track.track_id === chosen);
  const other = track ? { name: track.track.track_name, values: track.track.features } : two && { name: second.item.name, values: two.feature_vector };
  const sounds = [one.feature_vector, other?.values].filter(Boolean);
  const choose = (id) => setChosen(id === chosen ? undefined : id);

  return (
    <>
      <section className="chart panel">
        <div className="radar-box">
          <p className="legend">
            <span className="sound-0"><i className="key" />{first.item.name}</span>
            {other && <span className="sound-1"><i className="key" />{other.name}
              {track && <button className="plain" onClick={() => setChosen()} aria-label={t("groups.clear")}><Icon name="close" /></button>}</span>}
          </p>
          <Radar sounds={sounds} active={active} setActive={setActive}
            label={other ? t("sound.chartTwo", { name: first.item.name, other: other.name }) : t("sound.chart", { name: first.item.name })} />
        </div>
        <div>
          <Verdict all={all} />
          <ul className="measures" onPointerLeave={() => setActive()}>
            {MEASURES.map(({ key }, i) => (
              <li key={key} className={active === key ? "active" : ""}>
                <button aria-expanded={active === key} onClick={() => setActive(key)} onPointerEnter={() => setActive(key)} onFocus={() => setActive(key)}>
                  <span className="name">{t(`measure.${key}.name`)}</span>
                  <span className="bars">{sounds.map((values, n) => <i key={n} className={`sound-${n}`} style={{ width: `${levels(values)[i] * 100}%` }} />)}</span>
                  {sounds.map((values, n) => <span key={n} className={`value sound-${n}`}>{valueText(key, values[i])}</span>)}
                </button>
              </li>
            ))}
          </ul>
          <p className="explain" aria-live="polite">
            {active ? <><b>{t(`measure.${active}.name`)}.</b> {t(`measure.${active}.about`)} <small>{t("sound.inService", { key: active })}</small></> : t("sound.hint")}
          </p>
        </div>
      </section>
      {two ? <Both every={every} all={all} chosen={chosen} choose={choose} /> : <Groups sound={first} chosen={chosen} choose={choose} />}
      {track && (
        <div className="now sound-1" role="status">
          <span><b>{track.track.track_name}</b><small>{track.track.tags.map((tag) => t([`tags.${tag}`, tag])).join(", ")}</small></span>
          {track.song && <button className="main" onClick={() => setOpen(track)}>{t("groups.lyrics")}</button>}
          <button className="plain" onClick={() => setChosen()} aria-label={t("groups.clear")}><Icon name="close" /></button>
        </div>
      )}
      {open && <SongPanel track={open.song} album={open.album.type === "albums" ? open.album.item : open.song.album} onClose={() => setOpen()} />}
    </>
  );
}

/** In words: how alike the tracks are and in what they differ. */
function Verdict({ all }) {
  const { t } = useTranslation();
  const list = (keys) => keys.map((key) => t(`measure.${key}.name`)).join(", ");
  const reports = all.map((sound) => sound.report.data);
  const [one, two] = reports;
  const differ = two ? differences(one.feature_vector, two.feature_vector) : spread(one.track_features);
  const alone = one.track_features.length < 2;
  return (
    <div className="verdict">
      {reports.map((report, n) => (
        <div key={n} className={`sound-${n}`}>
          <h2>{two && <i className="key" />}{report.track_features.length < 2 ? t("sound.one") : t(`sound.alike.${alike(report.consistency_score)}`)}</h2>
          {report.track_features.length > 1 && <Score value={report.consistency_score} />}
        </div>
      ))}
      {(two || !alone) && <p>{differ.length ? <>{t(two ? "sound.differTwo" : "sound.differ")}: <b>{list(differ)}</b>.</> : t(two ? "sound.evenTwo" : "sound.even")}</p>}
      <details><summary>{t("sound.scoreWhat")}</summary><p>{t("sound.scoreText")}</p></details>
    </div>
  );
}

/** The scale is narrow, so the line starts at 75%: the two least similar songs of the demo get as much. */
function Score({ value }) {
  const { t } = useTranslation();
  return (
    <p className="score">
      <small>{t("sound.apart")}</small>
      <span className="line"><i style={{ left: `${Math.min(Math.max((value - 0.75) * 400, 0), 100)}%` }} /></span>
      <small>{t("sound.near")}</small>
      <span className="value">{Math.round(value * 100)}%</span>
    </p>
  );
}

function Groups({ sound, chosen, choose }) {
  const { t } = useTranslation();
  const { report, type, item, songs } = sound;
  const heard = report.data.track_features;
  const found = groups(heard);
  const total = songs.size;
  return (
    <section className="groups">
      <div className="heading">
        <h2>{t("groups.title")}</h2>
        <p>{t("groups.lead", { count: found.length })} {t("groups.pick")}</p>
      </div>
      <div className="panel"><TrackMap chosen={chosen} onChoose={choose}
        points={found.flatMap(({ tracks }, n) => tracks.map((track) => ({ track, look: `group-${Math.min(n, 3)}`, text: n + 1 })))} /></div>
      <div>
        {found.map(({ tracks, tags }, n) => (
          <div key={n} className={`panel group group-${Math.min(n, 3)}`}>
            <h3><i className="number">{n + 1}</i>{t("groups.group", { n: n + 1 })}<small>{t("tracksCount", { count: tracks.length })}</small></h3>
            <p>{tags.length ? tags.map((tag) => t([`tags.${tag}`, tag])).join(", ") : t("groups.noTags")}</p>
            <ul className="tracks">
              {tracks.map((track) => {
                const song = songs.get(track.track_id);
                return (
                  <li key={track.track_id}>
                    <button aria-pressed={track.track_id === chosen} onClick={() => choose(track.track_id)}>
                      <span>{track.track_name}{type === "playlists" && song && <small>{names(song.artists)}</small>}</span>
                      {song?.duration_ms && <small>{clock(song.duration_ms)}</small>}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
        {heard.length < total && <p>{t("sound.heard", { heard: heard.length, total })} {type === "playlists" && total > 50 && t("sound.limit")}</p>}
        {type === "albums" && <p className="actions"><Link className="button" to={`/rate/album/${item.id}`}>{t("groups.rateAlbum")}</Link></p>}
      </div>
    </section>
  );
}

function Both({ every, all, chosen, choose }) {
  const { t } = useTranslation();
  return (
    <section className="groups">
      <div className="heading"><h2>{t("groups.both")}</h2><p>{t("groups.pick")}</p></div>
      <div className="panel"><TrackMap chosen={chosen} onChoose={choose} points={every.map(({ track, look }) => ({ track, look, text: look === "sound-0" ? "1" : "2" }))} /></div>
      <div>
        {all.map((sound, n) => (
          <div key={n} className={`panel group sound-${n}`}>
            <h3><i className="number">{n + 1}</i>{sound.item.name}<small>{t("tracksCount", { count: sound.report.data.track_features.length })}</small></h3>
            <ul className="tracks">
              {sound.report.data.track_features.map((track) => (
                <li key={track.track_id}><button aria-pressed={track.track_id === chosen} onClick={() => choose(track.track_id)}><span>{track.track_name}</span></button></li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}
