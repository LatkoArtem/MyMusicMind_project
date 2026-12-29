import { useTranslation } from "react-i18next";
import { MEASURES, levels } from "../logic";

const CENTER = [250, 215], RADIUS = 160;
const point = (i, value) => {
  const angle = (i / MEASURES.length) * 2 * Math.PI - Math.PI / 2;
  return [CENTER[0] + Math.cos(angle) * RADIUS * value, CENTER[1] + Math.sin(angle) * RADIUS * value];
};
const outline = (values) => values.map((value, i) => point(i, value).map((n) => n.toFixed(1)).join(",")).join(" ");

/** One or two sounds on nine axes. The list next to the chart has the same values as text and works from the keyboard. */
export default function Radar({ sounds, active, setActive, label }) {
  const { t } = useTranslation();
  return (
    <svg className="radar" viewBox="0 22 500 380" role="img" aria-label={label}>
      {[0.25, 0.5, 0.75, 1].map((ring) => <polygon key={ring} className="ring" points={outline(MEASURES.map(() => ring))} />)}
      {MEASURES.map(({ key }, i) => {
        const [x, y] = point(i, 1);
        return <line key={key} className={key === active ? "axis active" : "axis"} x1={CENTER[0]} y1={CENTER[1]} x2={x} y2={y} />;
      })}
      {sounds.map((values, n) => {
        const all = levels(values);
        return (
          <g key={n} className={`sound-${n}`}>
            <polygon className="area" points={outline(all)} />
            {all.map((value, i) => <circle key={i} cx={point(i, value)[0]} cy={point(i, value)[1]} r={MEASURES[i].key === active ? 6 : 4} />)}
          </g>
        );
      })}
      {MEASURES.map(({ key }, i) => {
        const [x, y] = point(i, 1.1);
        const side = x > CENTER[0] + 20 ? "start" : x < CENTER[0] - 20 ? "end" : "middle";
        return (
          <g key={key} className={key === active ? "name active" : "name"} onPointerEnter={() => setActive(key)} onClick={() => setActive(key)}>
            <rect x={side === "start" ? x - 6 : side === "end" ? x - 114 : x - 60} y={y - 20} width="120" height="40" />
            <text x={x} y={y + 5} textAnchor={side}>{t(`measure.${key}.name`)}</text>
          </g>
        );
      })}
    </svg>
  );
}
