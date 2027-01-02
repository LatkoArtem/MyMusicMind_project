import { useContext } from "react";
import { clock, cover, names } from "../logic";
import { Picture } from "./basics";
import { Shared } from "./context";

/** Songs with covers. A press opens the song in the panel. */
export default function SongRows({ songs, numbered, under = (song) => names(song.artists) }) {
  const { song: opened, open } = useContext(Shared);
  return (
    <ol className="rows">
      {songs.map((song, i) => (
        <li key={song.id}>
          <button onClick={() => open({ track: song })} aria-pressed={opened?.track?.id === song.id}>
            {numbered && <i className="rank">{i + 1}</i>}
            <Picture src={cover(song)} />
            <span><b>{song.name}</b><small>{under(song)}</small></span>
            {song.duration_ms > 0 && <small className="end">{clock(song.duration_ms)}</small>}
          </button>
        </li>
      ))}
    </ol>
  );
}
