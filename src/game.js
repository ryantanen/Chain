import graphData from "./data/graph.json";
import puzzlesData from "./data/puzzles.json";

export const PUZZLES = puzzlesData;

// Build fast forward Set map and reverse Set map
const forwardMap = new Map();
const reverseMap = new Map();

for (const [word, nextList] of Object.entries(graphData)) {
  const fSet = new Set(nextList);
  forwardMap.set(word, fSet);
  for (const nxt of nextList) {
    if (!reverseMap.has(nxt)) reverseMap.set(nxt, new Set());
    reverseMap.get(nxt).add(word);
  }
}

export function normalizeWord(raw) {
  return (raw || "").trim().toLowerCase().replace(/[^a-z]/g, "");
}

const STOPWORDS = new Set([
  "the", "and", "for", "with", "from", "that", "this", "his", "her", "its",
  "our", "your", "their", "was", "were", "are", "been", "being", "have", "has",
  "had", "will", "would", "could", "should", "shall", "not", "but", "they",
  "them", "she", "him", "you", "who", "whom", "whose", "which", "what", "when",
  "where", "why", "how", "than", "then", "into", "onto", "upon", "about",
]);

const remoteEdgeCache = new Map();

export function isValidEdge(a, b) {
  const na = normalizeWord(a);
  const nb = normalizeWord(b);
  return Boolean(forwardMap.get(na)?.has(nb));
}

/**
 * Checks local compound/phrase graph first (0ms), then falls back to Datamuse
 * Google Books bigram collocations (free, CORS-enabled) for everyday phrases
 * like "group work", "small talk", "phone call", etc.
 */
export async function checkEdge(a, b) {
  const na = normalizeWord(a);
  const nb = normalizeWord(b);
  if (!na || !nb || na === nb) return false;
  if (forwardMap.get(na)?.has(nb)) return true;
  if (STOPWORDS.has(na) || STOPWORDS.has(nb)) return false;

  const key = `${na}|${nb}`;
  if (remoteEdgeCache.has(key)) return remoteEdgeCache.get(key);

  try {
    const res = await fetch(
      `https://api.datamuse.com/words?lc=${encodeURIComponent(na)}&sp=${encodeURIComponent(nb)}&max=1`
    );
    if (!res.ok) return false;
    const data = await res.json();
    const ok =
      Array.isArray(data) &&
      data.length > 0 &&
      data[0].word === nb &&
      (data[0].score || 0) >= 1500;
    remoteEdgeCache.set(key, ok);
    return ok;
  } catch {
    return false;
  }
}

export function getNextWords(word) {
  const set = forwardMap.get(normalizeWord(word));
  return set ? Array.from(set) : [];
}

export function getPrevWords(word) {
  const set = reverseMap.get(normalizeWord(word));
  return set ? Array.from(set) : [];
}

/**
 * Shortest directed path from `from` to `to` (inclusive), avoiding `blocked` words.
 * Returns array of words `[from, ..., to]` or `null` if unreachable.
 */
export function findShortestPath(from, to, blocked = new Set(), maxDepth = 10) {
  const start = normalizeWord(from);
  const end = normalizeWord(to);
  if (start === end) return [start];
  const queue = [[start, [start]]];
  const visited = new Set([start]);

  while (queue.length > 0) {
    const [cur, path] = queue.shift();
    if (path.length - 1 >= maxDepth) continue;
    const neighbors = forwardMap.get(cur);
    if (!neighbors) continue;
    for (const nxt of neighbors) {
      if (nxt === end) return [...path, nxt];
      if (!visited.has(nxt) && !blocked.has(nxt)) {
        visited.add(nxt);
        queue.push([nxt, [...path, nxt]]);
      }
    }
  }
  return null;
}

const EPOCH_MS = Date.UTC(2026, 11, 29); // Dec 29, 2026 = Edition #1

export function getTodayEdition() {
  const now = new Date();
  const localMidnightUtc = Date.UTC(
    now.getFullYear(),
    now.getMonth(),
    now.getDate()
  );
  const dayOffset = Math.max(0, Math.floor((localMidnightUtc - EPOCH_MS) / 86400000));
  const editionNumber = dayOffset + 1;
  const puzzle = PUZZLES[dayOffset % PUZZLES.length];
  const dateKey = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(
    now.getDate()
  ).padStart(2, "0")}`;
  const label = now.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
  return { editionNumber, dateKey, label, puzzle };
}

export function pickRandomPuzzle(excludeId) {
  const pool = PUZZLES.filter((p) => p.id !== excludeId);
  return pool[Math.floor(Math.random() * pool.length)] || PUZZLES[0];
}

export function scoreLabel(steps, par) {
  const diff = steps - par;
  if (diff < 0) return { tag: `${diff}`, name: "Under Par", tone: "great" };
  if (diff === 0) return { tag: "E", name: "Par", tone: "par" };
  if (diff === 1) return { tag: "+1", name: "Bogey", tone: "ok" };
  if (diff === 2) return { tag: "+2", name: "Double Bogey", tone: "warn" };
  return { tag: `+${diff}`, name: `+${diff} Over Par`, tone: "warn" };
}

const STORAGE_KEY = "chainpar-save-v1";

export function loadSave() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { streak: 0, lastCompletedDate: null, daily: {} };
    const parsed = JSON.parse(raw);
    return {
      streak: parsed.streak || 0,
      lastCompletedDate: parsed.lastCompletedDate || null,
      daily: parsed.daily || {},
    };
  } catch {
    return { streak: 0, lastCompletedDate: null, daily: {} };
  }
}

export function writeSave(data) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
  } catch {
    // ignore storage quota errors
  }
}

export function buildShareText({ editionNumber, mode, puzzle, path, hintsUsed }) {
  const steps = path.length - 1;
  const score = scoreLabel(steps, puzzle.par);
  const header =
    mode === "daily"
      ? `Chain #${editionNumber} · ${score.name} (${steps} / Par ${puzzle.par})`
      : `Chain Random · ${score.name} (${steps} / Par ${puzzle.par})`;
  const middleDots = "🟩".repeat(Math.max(0, path.length - 2));
  const chainLine = `${puzzle.start.toUpperCase()} → ${middleDots} → ${puzzle.end.toUpperCase()}`;
  const hintLine = hintsUsed > 0 ? ` · ${hintsUsed} hint${hintsUsed === 1 ? "" : "s"}` : "";
  return `${header}${hintLine}\n${chainLine}`;
}
