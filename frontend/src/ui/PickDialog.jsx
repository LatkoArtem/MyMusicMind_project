import { useContext, useState } from "react";
import { useTranslation } from "react-i18next";
import { cover, names, search } from "../logic";
import { Dialog, Empty, Picture, Search } from "./basics";
import { Shared } from "./context";

/** Chooses an album or a playlist. without: the address that is already on the chart. */
export default function PickDialog({ title, without, onPick, onClose }) {
  const { t } = useTranslation();
  const { lists } = useContext(Shared);
  const [words, setWords] = useState("");
  const all = ["albums", "playlists"].flatMap((type) => (lists[type].data?.items || []).map((item) => ({ type, item })))
    .filter(({ type, item }) => `${type}/${item.id}` !== without);
  const fits = search(all, words, ({ item }) => `${item.name} ${names(item.artists)}`);
  const found = ["albums", "playlists"].map((type) => [type, fits.filter((one) => one.type === type).map(({ item }) => item)]);
  return (
    <Dialog title={title} onClose={onClose} className="chooser">
      <Search value={words} onChange={setWords} label={t("search")} />
      {found.map(([type, items]) => items.length > 0 && (
        <section key={type}>
          <h3>{t(`library.${type}`)}</h3>
          <ul className="rows">
            {items.map((item) => (
              <li key={item.id}>
                <button onClick={() => onPick(`${type}/${item.id}`)}>
                  <Picture src={cover(item)} />
                  <span><b>{item.name}</b><small>{type === "albums" ? names(item.artists) : item.tracks?.total != null && t("tracksCount", { count: item.tracks.total })}</small></span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {found.every(([, items]) => !items.length) && <Empty icon="search">{t("nothing")}</Empty>}
    </Dialog>
  );
}
