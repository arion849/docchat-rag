/**
 * Anonymous session ID. The backend scopes every document to it, so visitors
 * only ever see their own uploads. It lives in this browser's localStorage.
 */

const KEY = "docchat-session";
const VALID = /^[A-Za-z0-9_-]{32,64}$/;

let cached: string | null = null;

function generate(): string {
  // getRandomValues, unlike randomUUID, also works on plain-HTTP LAN hosts.
  const bytes = crypto.getRandomValues(new Uint8Array(24));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

export function sessionId(): string {
  if (cached) return cached;
  let id: string | null = null;
  try {
    id = localStorage.getItem(KEY);
  } catch {
    // Storage blocked: fall through to an ID that lasts until reload.
  }
  if (!id || !VALID.test(id)) {
    id = generate();
    try {
      localStorage.setItem(KEY, id);
    } catch {
      // Same: keep it in memory only.
    }
  }
  cached = id;
  return id;
}
