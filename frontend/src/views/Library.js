import { useState } from "react";
import { Link, NavLink, Navigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { Choice, Dialog, Page, Picture, Search, Wait } from "../ui/basics";
import SongPanel, { SpotifyLink } from "../ui/SongPanel";
import { cover, names } from "../logic";

// path: where the server keeps the list, to: the page of an item. Songs and episodes open in a panel
const SECTIONS = {
  albums: { path: "/albums", to: "/albums/", under: (item) => names(item.artists) },
  playlists: { path: "/playlists", to: "/playlists/", under: (item, t) => item.tracks?.total != null && t("tracksCount", { count: item.tracks.total }) },
  liked: { path: "/liked-songs", item: (entry) => entry.track, under: (item) => names(item.artists) },
  artists: { path: "/artists", to: "/artists/", under: (item, t, language) => item.followers && t("library.followers", { number: item.followers.total.toLocaleString(language) }) },
  podcasts: { path: "/podcasts", to: "/podcasts/", under: (item) => item.publisher },
  episodes: { path: "/my-episodes", under: (item) => item.show?.name },
};

export default function Library({ profile, setProfile }) {
  const { t, i18n } = useTranslation();
  const { section } = useParams();
  const known = SECTIONS[section];
  const list = useGet(known?.path);
  const [words, setWords] = useState("");
  const [open, setOpen] = useState();
  if (!known) return <Navigate to="/library/albums" replace />;

  const view = profile.viewMode;
  const changeView = (viewMode) => {
    setProfile({ ...profile, viewMode });
    call("/profile/settings", "POST", { viewMode }).catch(() => {}); // the page has already changed
  };
  const items = (list.data?.items || []).map(known.item || ((entry) => entry)).filter((item) => item?.name);
  const found = items.map((item) => ({ item, under: known.under(item, t, i18n.language) || "" }))
    .filter(({ item, under }) => `${item.name} ${under}`.toLowerCase().includes(words.trim().toLowerCase()));

  return (
    <Page title={t("library.title")}>
      <nav className="tabs" aria-label={t("library.sections")}>
        {Object.keys(SECTIONS).map((name) => <NavLink key={name} to={`/library/${name}`} onClick={() => setWords("")}>{t(`library.${name}`)}</NavLink>)}
      </nav>
      <div className="tools">
        <Search value={words} onChange={setWords} label={t("search")} />
        <Choice label={t("library.view")} value={view} onChange={changeView} options={[["grid", t("library.grid")], ["list", t("library.list")]]} />
      </div>
      {!list.data ? <Wait of={list} /> : !items.length ? <p className="wait">{t("library.empty")}</p> : !found.length ? <p className="wait">{t("nothing")}</p> : (
        <ul className={view === "list" ? "rows" : "tiles"}>
          {found.map(({ item, under }) => {
            const inside = <><Picture src={cover(item)} artist={section === "artists"} /><span><b>{item.name}</b><small>{under}</small></span></>;
            return <li key={item.id}>{known.to ? <Link to={known.to + item.id}>{inside}</Link> : <button onClick={() => setOpen(item)}>{inside}</button>}</li>;
          })}
        </ul>
      )}
      {open && (section === "liked" ? <SongPanel track={open} onClose={() => setOpen()} /> : (
        <Dialog title={open.name} className="side" onClose={() => setOpen()}>
          <div className="song">
            <Picture src={cover(open)} large />
            <p className="lead">{open.show?.name}</p>
            <p>{open.description}</p>
            <p className="actions">{open.show && <Link className="button" to={`/podcasts/${open.show.id}`}>{t("podcast.episodes")}</Link>}<SpotifyLink item={open} /></p>
          </div>
        </Dialog>
      ))}
    </Page>
  );
}
