import { useState } from "react";
import { useTranslation } from "react-i18next";
import { levels } from "../logic";

const SIZE = 460, EDGE = 26;
const place = (value) => EDGE + value * (SIZE - 2 * EDGE);

/** Tracks as dots. points: [{ track, look, text }], text is written in the dot. The lists of tracks have the same buttons for the keyboard. */
export default function TrackMap({ points, chosen, onChoose }) {
  const { t } = useTranslation();
  const [near, setNear] = useState();
  const named = points.find(({ track }) => track.track_id === (near || chosen));
  const spot = (track) => {
    const [, dance, energy] = levels(track.features);
    return [place(dance), SIZE - place(energy)];
  };
  const [x, y] = named ? spot(named.track) : [];
  // about 9 units for a letter: the name stays inside the map
  const half = named ? named.track.track_name.length * 4.6 : 0;
  const side = x < half ? "start" : x > SIZE - half ? "end" : "middle";
  return (
    <div className="map">
      <span className="up">↑ {t("groups.energy")}</span>
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label={t("groups.map")}>
        <rect className="ground" width={SIZE} height={SIZE} rx="12" />
        {[0.25, 0.5, 0.75].map((at) => <path key={at} className="ring" d={`M${EDGE} ${place(at)}H${SIZE - EDGE}M${place(at)} ${EDGE}V${SIZE - EDGE}`} />)}
        {points.map(({ track, look, text }) => {
          const [cx, cy] = spot(track);
          return (
            <g key={`${look}-${track.track_id}`} className={`dot ${look}${track.track_id === chosen ? " chosen" : ""}`}
              onPointerEnter={() => setNear(track.track_id)} onPointerLeave={() => setNear()} onClick={() => onChoose(track)}>
              <circle className="hit" cx={cx} cy={cy} r="20" />
              <circle cx={cx} cy={cy} r="12" />
              <text x={cx} y={cy + 4.5} textAnchor="middle">{text}</text>
            </g>
          );
        })}
        {named && <text className="tip" x={x} y={y < 50 ? y + 34 : y - 20} textAnchor={side}>{named.track.track_name}</text>}
      </svg>
      <span className="right">{t("groups.dance")} <i>↑</i></span>
    </div>
  );
}
