import { useState } from "react";
import { useTranslation } from "react-i18next";
import { cover, names } from "../logic";
import { Dialog, Picture, Search } from "./basics";

/** Chooses an album or a playlist. lists: { albums, playlists }, without: the address that is already on the chart. */
export default function PickDialog({ title, lists, without, onPick, onClose }) {
  const { t } = useTranslation();
  const [words, setWords] = useState("");
  const fits = (item) => `${item.name} ${names(item.artists)}`.toLowerCase().includes(words.trim().toLowerCase());
  const found = ["albums", "playlists"].map((type) => [type, lists[type].filter((item) => fits(item) && `${type}/${item.id}` !== without)]);
  return (
    <Dialog title={title} onClose={onClose} className="chooser">
      <Search value={words} onChange={setWords} label={t("search")} />
      {found.map(([type, items]) => items.length > 0 && (
        <section key={type}>
          <h3>{t(`sound.${type}`)}</h3>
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
      {found.every(([, items]) => !items.length) && <p className="wait">{t("nothing")}</p>}
    </Dialog>
  );
}
