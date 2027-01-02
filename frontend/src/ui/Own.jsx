import { useContext, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useGet } from "../api";
import { cover, names, search } from "../logic";
import { Choice, Icon, Picture, Search, Wait } from "./basics";
import { Shared } from "./context";

const KINDS = ["albums", "playlists", "podcasts"];

/** The library beside every page: albums, playlists and podcasts in one list. The search also finds liked songs and songs of saved albums. */
export default function Own() {
  const { t } = useTranslation();
  const { lists, song: opened, open } = useContext(Shared);
  const { pathname } = useLocation();
  const [query] = useSearchParams();
  const [kind, setKind] = useState();
  const [words, setWords] = useState("");
  const songsToo = Boolean(words.trim()) && !kind;
  const liked = useGet(songsToo && "/liked-songs");
  const under = {
    albums: (item) => names(item.artists),
    playlists: (item) => item.tracks?.total != null && t("tracksCount", { count: item.tracks.total }),
    podcasts: (item) => item.publisher,
  };
  const all = KINDS.filter((name) => !kind || kind === name).flatMap((name) => (lists[name].data?.items || []).map((item) => ({
    item, address: `${name}/${item.id}`, text: [t(`library.one.${name}`), under[name](item)].filter(Boolean).join(" · "),
  })));
  if (songsToo) {
    const songs = new Map((lists.albums.data?.items || []).flatMap((album) => (album.tracks?.items || []).map((track) => [track.id, { track, album }])));
    (liked.data?.items || []).forEach(({ track }) => track && songs.set(track.id, { track }));
    songs.forEach((song, id) => all.push({ item: { ...song.track, images: (song.album || song.track.album)?.images }, song, address: `songs/${id}`, text: `${t("library.one.songs")} · ${names(song.track.artists)}` }));
  }
  const found = search(all, words, ({ item, text }) => `${item.name} ${text}`);
  const first = lists.albums.data?.items[0];
  const here = pathname === "/compare" ? [query.get("a"), query.get("b")] : [pathname === "/" && first ? `albums/${first.id}` : pathname.slice(1)];
  const broken = KINDS.map((name) => lists[name]).find((list) => list.error);
  return (
    <section className="block own" aria-label={t("library.yours")}>
      <Link to="/library" className="own-title"><Icon name="library" /><span>{t("library.yours")}</span></Link>
      <div className="own-tools">
        <Choice label={t("library.filter")} value={kind} onChange={(name) => setKind(name === kind ? undefined : name)} options={KINDS.map((name) => [name, t(`library.${name}`)])} />
        <Search value={words} onChange={setWords} label={t("library.find")} />
      </div>
      <div className="own-list">
        {broken ? <Wait of={broken} /> : !KINDS.every((name) => lists[name].data) ? <Wait of={{}} lines={8} /> : !found.length ? <p className="none">{t(words ? "nothing" : "library.empty")}</p> : (
          <ul className="rows">
            {found.map(({ item, song, address, text }) => {
              const inside = <><Picture src={cover(item)} /><span><b>{item.name}</b><small>{text}</small></span></>;
              return (
                <li key={address}>
                  {song ? <button title={`${item.name}. ${text}`} aria-pressed={opened?.track?.id === item.id} onClick={() => open(song)}>{inside}</button>
                    : <Link to={`/${address}`} title={`${item.name}. ${text}`} aria-current={here.includes(address) ? "page" : undefined} className={here[1] === address ? "second" : ""}>{inside}</Link>}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
}
