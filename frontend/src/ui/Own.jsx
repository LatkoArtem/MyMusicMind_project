import { useContext, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { cover, names } from "../logic";
import { Choice, Icon, Picture, Search, Wait } from "./basics";
import { Shared } from "./context";

const KINDS = ["albums", "playlists", "podcasts"];

/** The library beside every page: albums, playlists and podcasts in one list. */
export default function Own() {
  const { t } = useTranslation();
  const { lists } = useContext(Shared);
  const { pathname } = useLocation();
  const [query] = useSearchParams();
  const [kind, setKind] = useState();
  const [words, setWords] = useState("");
  const under = {
    albums: (item) => names(item.artists),
    playlists: (item) => item.tracks?.total != null && t("tracksCount", { count: item.tracks.total }),
    podcasts: (item) => item.publisher,
  };
  const all = KINDS.filter((name) => !kind || kind === name).flatMap((name) => (lists[name].data?.items || []).map((item) => ({
    item, address: `${name}/${item.id}`, text: [t(`library.one.${name}`), under[name](item)].filter(Boolean).join(" · "),
  })));
  const found = all.filter(({ item, text }) => `${item.name} ${text}`.toLowerCase().includes(words.trim().toLowerCase()));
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
            {found.map(({ item, address, text }) => (
              <li key={address}>
                <Link to={`/${address}`} title={`${item.name}. ${text}`} aria-current={here.includes(address) ? "page" : undefined} className={here[1] === address ? "second" : ""}>
                  <Picture src={cover(item)} />
                  <span><b>{item.name}</b><small>{text}</small></span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
