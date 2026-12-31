import { createContext, useSyncExternalStore } from "react";

/** The lists of the library, the song in the side panel and the title of the page. App keeps them, every part of the page reads them. */
export const Shared = createContext({});

/** Whether the window fits the query, for example "(min-width: 1200px)". */
export const useMedia = (query) => useSyncExternalStore((changed) => {
  const media = window.matchMedia(query);
  media.addEventListener("change", changed);
  return () => media.removeEventListener("change", changed);
}, () => window.matchMedia(query).matches);
