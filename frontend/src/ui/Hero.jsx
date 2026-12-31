import { useEffect, useState } from "react";
import { tint } from "../logic";
import { Picture, useTitle } from "./basics";

const known = new Map();

/** The main color of a cover as "r g b". It is counted from the picture itself, in a copy of 24 by 24 points. */
export function useTint(src) {
  const [color, setColor] = useState(known.get(src));
  useEffect(() => {
    if (!src || known.has(src)) { setColor(known.get(src)); return undefined; }
    let wanted = true;
    const picture = new Image();
    picture.crossOrigin = "anonymous";
    picture.onload = () => {
      const canvas = Object.assign(document.createElement("canvas"), { width: 24, height: 24 });
      const paper = canvas.getContext("2d", { willReadFrequently: true });
      paper.drawImage(picture, 0, 0, 24, 24);
      known.set(src, tint(paper.getImageData(0, 0, 24, 24).data).join(" "));
      if (wanted) setColor(known.get(src));
    };
    picture.src = src; // when the picture does not load or may not be read, the top stays grey
    return () => { wanted = false; };
  }, [src]);
  return color;
}

/** The top of a page about one thing: its cover, its name in large letters, and the color of the cover behind them. */
export default function Hero({ src, artist, kind, name, children }) {
  const color = useTint(src);
  useTitle(name);
  const length = name?.length ?? 12;
  return (
    <div className="hero" style={color && { "--tint": `rgb(${color})` }}>
      {name ? <Picture src={src} artist={artist} size="huge" /> : <i className="cover huge bone" />}
      <div>
        <p className="kind">{kind}</p>
        {name ? <h1 className={length <= 14 ? "short" : length <= 24 ? "" : "long"}>{name}</h1> : <i className="bone title" />}
        {children}
      </div>
    </div>
  );
}
