import { startTransition, useCallback, useEffect, useMemo, useState } from "react";

/** The published demo is built in a mode of its own. */
export const DEMO = import.meta.env.MODE === "demo";

/** A request to the server. The published demo has no server: demoServer.js answers from a file made by backend/export_demo.py. */
export async function call(path, method = "GET", body) {
  if (DEMO) return (await import("./demoServer")).answer(path, method, body);
  const reply = await fetch(path, {
    method,
    credentials: "include",
    headers: { Accept: "application/json", ...(body && { "Content-Type": "application/json" }) },
    body: body && JSON.stringify(body),
  });
  const data = await reply.json().catch(() => null);
  if (!reply.ok) throw Object.assign(new Error(data?.error || `The server answered ${reply.status}`), { status: reply.status });
  return data;
}

/** The answer for path as { data, error, retry }. Both are empty while it loads. path may be empty.
 *  An answer is drawn as a transition: React does it in short steps, and the page reacts to the reader in between. */
export function useGet(path) {
  const [state, setState] = useState({});
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  useEffect(() => {
    if (!path) return undefined;
    let wanted = true;
    setState({ path });
    call(path).then(
      (data) => wanted && startTransition(() => setState({ path, data })),
      (error) => wanted && setState({ path, error })
    );
    return () => { wanted = false; };
  }, [path, attempt]);
  const { data, error } = state.path === path ? state : {}; // an answer for the previous address is not shown
  return useMemo(() => ({ data, error, retry }), [data, error, retry]);
}
