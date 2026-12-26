import ArtistIcon from "../images/ProfileIcon.png";
import DiscIcon from "../images/DiscIcon.png";

// Spotify has no picture for some artists and playlists. A white icon takes its place.
const Picture = ({ src, alt, className, artist = false }) => (
  <img
    src={src || (artist ? ArtistIcon : DiscIcon)}
    alt={alt}
    className={className}
    style={src ? undefined : { filter: "invert(1)", opacity: 0.5, boxShadow: "none" }}
  />
);

export default Picture;
