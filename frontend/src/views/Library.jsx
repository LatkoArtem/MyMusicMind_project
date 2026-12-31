import { useContext, useState } from "react";
import { Link, NavLink, Navigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { call, useGet } from "../api";
import { Dialog, Empty, Icon, Page, Picture, Search, Shelf, Tile, Wait } from "../ui/basics";
import { Shared } from "../ui/context";
import { SpotifyLink } from "../ui/SpotifyLink";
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
const itemsOf = (name, list) => (list.data?.items || []).map(SECTIONS[name].item || ((entry) => entry)).filter((item) => item?.name);

/** The whole library as rows of covers, or one part of it with search and a choice between covers and a list. */
export default function Library({ profile, setProfile }) {
  const { t } = useTranslation();
  const { section } = useParams();
  const { open } = useContext(Shared);
  const [episode, setEpisode] = useState();
  if (section && !SECTIONS[section]) return <Navigate to="/library" replace />;
  const show = (name) => (item) => (name === "liked" ? open({ track: item }) : setEpisode(item));
  return (
    <Page title={section ? t(`library.${section}`) : t("library.yours")}>
      <nav className="tabs" aria-label={t("library.sections")}>
        <NavLink className="chip" to="/library" end>{t("library.everything")}</NavLink>
        {Object.keys(SECTIONS).map((name) => <NavLink key={name} className="chip" to={`/library/${name}`}>{t(`library.${name}`)}</NavLink>)}
      </nav>
      {section ? <Part key={section} name={section} show={show(section)} profile={profile} setProfile={setProfile} />
        : Object.keys(SECTIONS).map((name) => <Row key={name} name={name} show={show(name)} />)}
      {episode && (
        <Dialog title={episode.name} className="side" onClose={() => setEpisode()}>
          <div className="song">
            <Picture src={cover(episode)} size="wide" />
            <p className="by">{episode.show?.name}</p>
            <p>{episode.description}</p>
            <p className="actions">{episode.show && <Link className="button" to={`/podcasts/${episode.show.id}`}>{t("podcast.episodes")}</Link>}<SpotifyLink item={episode} /></p>
          </div>
        </Dialog>
      )}
    </Page>
  );
}

function Row({ name, show }) {
  const { t, i18n } = useTranslation();
  const known = SECTIONS[name];
  const list = useGet(known.path);
  const items = itemsOf(name, list).slice(0, 20);
  return (
    <Shelf title={t(`library.${name}`)} more={`/library/${name}`}>
      {list.error ? <li className="wide"><Wait of={list} /></li> : !list.data ? Array.from({ length: 5 }, (_, i) => <li key={i}><i className="cover bone" /></li>)
        : !items.length ? <li className="wide none">{t("library.empty")}</li>
          : items.map((item) => <Tile key={item.id} src={cover(item)} artist={name === "artists"} name={item.name} under={known.under(item, t, i18n.language)} to={known.to && known.to + item.id} onOpen={() => show(item)} />)}
    </Shelf>
  );
}

function Part({ name, show, profile, setProfile }) {
  const { t, i18n } = useTranslation();
  const known = SECTIONS[name];
  const list = useGet(known.path);
  const [words, setWords] = useState("");
  const view = profile.viewMode;
  const changeView = (viewMode) => {
    setProfile({ ...profile, viewMode });
    call("/profile/settings", "POST", { viewMode }).catch(() => {}); // the page has already changed
  };
  const items = itemsOf(name, list);
  const found = items.map((item) => ({ item, under: known.under(item, t, i18n.language) || "" }))
    .filter(({ item, under }) => `${item.name} ${under}`.toLowerCase().includes(words.trim().toLowerCase()));
  return (
    <>
      <div className="tools">
        <Search value={words} onChange={setWords} label={t("search")} />
        <div className="views" role="group" aria-label={t("library.view")}>
          {["grid", "list"].map((mode) => <button key={mode} className="plain" aria-pressed={view === mode} aria-label={t(`library.${mode}`)} title={t(`library.${mode}`)} onClick={() => changeView(mode)}><Icon name={mode} /></button>)}
        </div>
      </div>
      {!list.data ? <Wait of={list} lines={6} /> : !items.length ? <Empty>{t("library.empty")}</Empty> : !found.length ? <Empty icon="search">{t("nothing")}</Empty> : (
        <ul className={view === "list" ? "rows" : "tiles"}>
          {found.map(({ item, under }) => <Tile key={item.id} src={cover(item)} artist={name === "artists"} name={item.name} under={under} to={known.to && known.to + item.id} onOpen={() => show(item)} />)}
        </ul>
      )}
    </>
  );
}
