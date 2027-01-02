// What this browser remembers. All pages of latkoartem.github.io share one storage, so every key begins with the name of the app.
const kept = {}; // a browser that forbids storage keeps the choices here, until the page is closed
const own = (key) => `mmm.${key}`;

export const remembered = (key) => { try { return kept[key] ?? localStorage.getItem(own(key)); } catch { return null; } };
export const remember = (key, value) => { try { localStorage.setItem(own(key), value); delete kept[key]; } catch { kept[key] = value; } };

/** The language chosen in this browser before, otherwise the first one of the reader's own languages that the app has. */
export const firstLanguage = () => [remembered("language"), ...navigator.languages].map((one) => one?.slice(0, 2)).find((one) => one === "en" || one === "uk") || "en";
