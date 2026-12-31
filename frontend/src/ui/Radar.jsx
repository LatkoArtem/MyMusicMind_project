import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { MEASURES, levels } from "../logic";

const CENTER = [250, 215], RADIUS = 160;
const point = (i, value) => {
  const angle = (i / MEASURES.length) * 2 * Math.PI - Math.PI / 2;
  return [CENTER[0] + Math.cos(angle) * RADIUS * value, CENTER[1] + Math.sin(angle) * RADIUS * value];
};
const outline = (values) => values.map((value, i) => point(i, value).map((n) => n.toFixed(1)).join(",")).join(" ");

/** Moves the drawn shapes to the new ones in 250 ms, so that another album is seen as a change of the shape.
 *  While there is no data the last shape stays. */
function useMoving(target) {
  const [shown, setShown] = useState([]);
  const last = useRef(shown);
  const wanted = JSON.stringify(target);
  useEffect(() => {
    const goal = JSON.parse(wanted);
    const draw = (shapes) => { last.current = shapes; setShown(shapes); };
    if (!goal.length) return undefined;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { draw(goal); return undefined; }
    const from = goal.map((shape, n) => last.current[n] || last.current[0] || shape.map(() => 0));
    let frame, start;
    const step = (now) => {
      start ??= now;
      const done = Math.min((now - start) / 250, 1), way = 1 - (1 - done) ** 3;
      draw(goal.map((shape, n) => shape.map((value, i) => from[n][i] + (value - from[n][i]) * way)));
      if (done < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [wanted]);
  return shown;
}

/** The shapes are apart from the axes, so a step of the movement draws only them. */
function Shapes({ sounds, looks, active }) {
  return useMoving(sounds.map(levels)).map((values, n) => (
    <g key={n} className={looks[n]}>
      <polygon className="area" points={outline(values)} />
      {values.map((value, i) => <circle key={i} cx={point(i, value)[0]} cy={point(i, value)[1]} r={MEASURES[i].key === active ? 7 : 4.5} />)}
    </g>
  ));
}

/** One or two sounds on nine axes. looks: a class for each sound. The list next to the chart has the same values as text
 *  and works from the keyboard. */
export default function Radar({ sounds, looks = ["sound-0", "sound-1"], active, setActive, label }) {
  const { t } = useTranslation();
  return (
    <svg className={`radar${sounds.length ? "" : " idle"}`} viewBox="0 22 500 374" role="img" aria-label={label}>
      <polygon className="ground" points={outline(MEASURES.map(() => 1))} />
      {[0.25, 0.5, 0.75].map((ring) => <polygon key={ring} className="ring" points={outline(MEASURES.map(() => ring))} />)}
      {MEASURES.map(({ key }, i) => {
        const [x, y] = point(i, 1);
        return <line key={key} className={key === active ? "axis active" : "axis"} x1={CENTER[0]} y1={CENTER[1]} x2={x} y2={y} />;
      })}
      <Shapes sounds={sounds} looks={looks} active={active} />
      {MEASURES.map(({ key }, i) => {
        const [x, y] = point(i, 1.1);
        const side = x > CENTER[0] + 20 ? "start" : x < CENTER[0] - 20 ? "end" : "middle";
        return (
          <g key={key} className={key === active ? "name active" : "name"} onPointerEnter={() => setActive?.(key)} onClick={() => setActive?.(key)}>
            <rect x={side === "start" ? x - 6 : side === "end" ? x - 114 : x - 60} y={y - 20} width="120" height="40" />
            <text x={x} y={y + 5} textAnchor={side}>{t(`measure.${key}.name`)}</text>
          </g>
        );
      })}
    </svg>
  );
}
