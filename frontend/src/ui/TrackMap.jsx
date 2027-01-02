import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { places } from "../logic";

const SIZE = 460, EDGE = 26, GAP = 34 / (SIZE - 2 * EDGE); // 34 units from dot to dot: the larger dots of a phone do not touch either
const at = (value) => EDGE + value * (SIZE - 2 * EDGE);
const percent = (value) => `${Math.round(value * 100)}%`;

/** Tracks as dots. points: [{ track, look, text }], text is written in the dot. The lists of tracks have the same buttons for the keyboard. */
export default function TrackMap({ points, chosen, onChoose }) {
  const { t } = useTranslation();
  const [near, setNear] = useState();
  const key = points.map(({ track }) => track.track_id).join();
  // eslint-disable-next-line react-hooks/exhaustive-deps -- points are a new list at every drawing, the key tells when the tracks change
  const { ends: [dance, energy], spots } = useMemo(() => places(points.map(({ track }) => track), GAP), [key]);
  const shown = points.findIndex(({ track }) => track.track_id === near && near !== chosen); // the panel already names the chosen one
  const name = points[shown]?.track.track_name;
  const [x, y] = name ? [at(spots[shown][0]), SIZE - at(spots[shown][1])] : [];
  // about 9 units for a letter: the name stays inside the map
  const half = name ? name.length * 4.6 : 0;
  const side = x < half ? "start" : x > SIZE - half ? "end" : "middle";
  return (
    <div className="map">
      <p className="up">↑ {t("groups.energy")}</p>
      <p className="energy"><span>{percent(energy[1])}</span><span>{percent(energy[0])}</span></p>
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label={t("groups.map")}>
        <rect className="ground" width={SIZE} height={SIZE} rx="12" />
        {[0, 0.25, 0.5, 0.75, 1].map((part) => <path key={part} className="ring" d={`M${EDGE} ${at(part)}H${SIZE - EDGE}M${at(part)} ${EDGE}V${SIZE - EDGE}`} />)}
        {points.map(({ track, look, text }, i) => {
          const [cx, cy] = [at(spots[i][0]), SIZE - at(spots[i][1])];
          return (
            <g key={`${look}-${track.track_id}`} className={`dot ${look}${track.track_id === chosen ? " chosen" : ""}`}
              onPointerEnter={() => setNear(track.track_id)} onPointerLeave={() => setNear()} onClick={() => onChoose(track)}>
              <circle className="hit" cx={cx} cy={cy} r="20" />
              <circle cx={cx} cy={cy} r="12" />
              <text x={cx} y={cy + 4.5} textAnchor="middle">{text}</text>
            </g>
          );
        })}
        {name && <text className="tip" x={x} y={y < 50 ? y + 34 : y - 20} textAnchor={side}>{name}</text>}
      </svg>
      <p className="dance"><span>{percent(dance[0])}</span><span>{t("groups.dance")} <i>↑</i></span><span>{percent(dance[1])}</span></p>
    </div>
  );
}
