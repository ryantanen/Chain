import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  buildShareText,
  checkEdge,
  findShortestPath,
  getTodayEdition,
  loadSave,
  normalizeWord,
  pickRandomPuzzle,
  scoreLabel,
  writeSave,
} from "./game";

function createFreshState(puzzle) {
  return {
    topChain: [puzzle.start],
    bottomChain: [puzzle.end],
    direction: "down",
    solved: false,
    hintsUsed: 0,
    activeHint: null,
  };
}

export default function App() {
  const today = useMemo(() => getTodayEdition(), []);
  const [save, setSave] = useState(() => loadSave());
  const [mode, setMode] = useState("daily");
  const [randomPuzzle, setRandomPuzzle] = useState(() =>
    pickRandomPuzzle(today.puzzle.id)
  );

  const puzzle = mode === "daily" ? today.puzzle : randomPuzzle;

  const [state, setState] = useState(() => {
    const savedToday = loadSave().daily[today.dateKey];
    if (savedToday && savedToday.puzzleId === today.puzzle.id) {
      return savedToday.state;
    }
    return createFreshState(today.puzzle);
  });

  const [input, setInput] = useState("");
  const [checking, setChecking] = useState(false);
  const [message, setMessage] = useState(null);
  const [shaking, setShaking] = useState(false);
  const [copied, setCopied] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    if (mode !== "daily") return;
    setSave((prev) => {
      let nextStreak = prev.streak;
      let nextLastDate = prev.lastCompletedDate;

      if (state.solved && prev.lastCompletedDate !== today.dateKey) {
        const yesterday = new Date();
        yesterday.setDate(yesterday.getDate() - 1);
        const yKey = `${yesterday.getFullYear()}-${String(
          yesterday.getMonth() + 1
        ).padStart(2, "0")}-${String(yesterday.getDate()).padStart(2, "0")}`;
        nextStreak = prev.lastCompletedDate === yKey ? prev.streak + 1 : 1;
        nextLastDate = today.dateKey;
      }

      const next = {
        streak: nextStreak,
        lastCompletedDate: nextLastDate,
        daily: {
          ...prev.daily,
          [today.dateKey]: {
            puzzleId: today.puzzle.id,
            state,
          },
        },
      };
      writeSave(next);
      return next;
    });
  }, [mode, state, today.dateKey, today.puzzle.id]);

  const topHead = state.topChain[state.topChain.length - 1];
  const bottomHead = state.bottomChain[0];
  const fullPath = state.solved
    ? [...state.topChain, ...state.bottomChain]
    : null;
  const currentSteps = state.solved
    ? fullPath.length - 1
    : state.topChain.length - 1 + (state.bottomChain.length - 1);

  const usedWords = useMemo(
    () => new Set([...state.topChain, ...state.bottomChain]),
    [state.topChain, state.bottomChain]
  );

  const triggerError = (text) => {
    setMessage({ type: "error", text });
    setShaking(true);
    setTimeout(() => setShaking(false), 300);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (state.solved || checking) return;
    const word = normalizeWord(input);
    if (!word) return;

    if (usedWords.has(word)) {
      triggerError(`${word.toUpperCase()} is already in your chain`);
      return;
    }

    setChecking(true);
    try {
      if (state.direction === "down") {
        const valid = await checkEdge(topHead, word);
        if (!valid) {
          triggerError(`"${topHead} ${word}" not found`);
          return;
        }
        const connects = await checkEdge(word, bottomHead);
        const nextTop = [...state.topChain, word];
        setState((prev) => ({
          ...prev,
          topChain: nextTop,
          solved: connects,
          activeHint: null,
        }));
        setInput("");
        setMessage(null);
      } else {
        const valid = await checkEdge(word, bottomHead);
        if (!valid) {
          triggerError(`"${word} ${bottomHead}" not found`);
          return;
        }
        const connects = await checkEdge(topHead, word);
        const nextBottom = [word, ...state.bottomChain];
        setState((prev) => ({
          ...prev,
          bottomChain: nextBottom,
          solved: connects,
          activeHint: null,
        }));
        setInput("");
        setMessage(null);
      }
    } finally {
      setChecking(false);
      inputRef.current?.focus();
    }
  };

  const handleUndo = () => {
    if (state.solved) return;
    if (state.direction === "down" && state.topChain.length > 1) {
      setState((prev) => ({
        ...prev,
        topChain: prev.topChain.slice(0, -1),
        activeHint: null,
      }));
    } else if (state.direction === "up" && state.bottomChain.length > 1) {
      setState((prev) => ({
        ...prev,
        bottomChain: prev.bottomChain.slice(1),
        activeHint: null,
      }));
    } else if (state.topChain.length > 1) {
      setState((prev) => ({
        ...prev,
        topChain: prev.topChain.slice(0, -1),
        activeHint: null,
      }));
    } else if (state.bottomChain.length > 1) {
      setState((prev) => ({
        ...prev,
        bottomChain: prev.bottomChain.slice(1),
        activeHint: null,
      }));
    }
    setMessage(null);
    inputRef.current?.focus();
  };

  const trimTopTo = (idx) => {
    if (state.solved) return;
    setState((prev) => ({
      ...prev,
      topChain: prev.topChain.slice(0, idx + 1),
      direction: "down",
      activeHint: null,
    }));
    setMessage(null);
    inputRef.current?.focus();
  };

  const trimBottomFrom = (idx) => {
    if (state.solved) return;
    setState((prev) => ({
      ...prev,
      bottomChain: prev.bottomChain.slice(idx),
      direction: "up",
      activeHint: null,
    }));
    setMessage(null);
    inputRef.current?.focus();
  };

  const handleHint = () => {
    if (state.solved) return;
    const blocked = new Set(usedWords);
    blocked.delete(topHead);
    blocked.delete(bottomHead);
    const sp = findShortestPath(topHead, bottomHead, blocked, 8);

    if (!sp || sp.length < 3) {
      setMessage({ type: "info", text: "Dead end — undo to try another branch" });
      return;
    }

    const hintWord = state.direction === "down" ? sp[1] : sp[sp.length - 2];
    const masked = `${hintWord[0].toUpperCase()}${"_".repeat(hintWord.length - 1)} (${hintWord.length})`;

    setState((prev) => ({
      ...prev,
      hintsUsed: prev.hintsUsed + 1,
      activeHint: masked,
    }));
    setMessage({
      type: "info",
      text:
        state.direction === "down"
          ? `${topHead} + ${masked}`
          : `${masked} + ${bottomHead}`,
    });
    inputRef.current?.focus();
  };

  const switchToRandom = () => {
    const next = pickRandomPuzzle(puzzle.id);
    setRandomPuzzle(next);
    setMode("random");
    setState(createFreshState(next));
    setInput("");
    setMessage(null);
    setCopied(false);
    setTimeout(() => inputRef.current?.focus(), 0);
  };

  const switchToDaily = () => {
    setMode("daily");
    const savedToday = save.daily[today.dateKey];
    if (savedToday && savedToday.puzzleId === today.puzzle.id) {
      setState(savedToday.state);
    } else {
      setState(createFreshState(today.puzzle));
    }
    setInput("");
    setMessage(null);
    setCopied(false);
    setTimeout(() => inputRef.current?.focus(), 0);
  };

  const handleCopy = async () => {
    if (!fullPath) return;
    const text = buildShareText({
      editionNumber: today.editionNumber,
      mode,
      puzzle,
      path: fullPath,
      hintsUsed: state.hintsUsed,
    });
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setMessage({ type: "info", text });
    }
  };

  const canUndo =
    !state.solved &&
    (state.topChain.length > 1 || state.bottomChain.length > 1);
  const score = state.solved ? scoreLabel(currentSteps, puzzle.par) : null;

  return (
    <div className="page">
      <header className="header">
        <div className="header-left">
          <h1 className="title">Chain</h1>
          <span className="meta">
            {mode === "daily" ? `#${today.editionNumber}` : "Random"} · Par{" "}
            {puzzle.par}
          </span>
        </div>
        <div className="header-right">
          <button
            type="button"
            className="text-btn"
            onClick={mode === "daily" ? switchToRandom : switchToDaily}
          >
            {mode === "daily" ? "Random" : "Daily"}
          </button>
          <button
            type="button"
            className="text-btn"
            onClick={() => setShowHelp(true)}
            aria-label="How to play"
          >
            ?
          </button>
        </div>
      </header>

      <main className="main">
        <div className={`stack ${state.solved ? "stack-solved" : ""}`}>
          {state.topChain.map((word, idx) => {
            const isStart = idx === 0;
            const isHead = idx === state.topChain.length - 1;
            return (
              <React.Fragment key={`t-${idx}-${word}`}>
                {idx > 0 && <div className="wire" />}
                <button
                  type="button"
                  disabled={state.solved || isHead}
                  onClick={() => trimTopTo(idx)}
                  className={`tile ${isStart ? "tile-anchor" : "tile-word"}`}
                >
                  {word}
                </button>
              </React.Fragment>
            );
          })}

          {state.solved ? (
            <div className="wire wire-win" />
          ) : (
            <>
              <div className="wire" />
              <form
                className={`input-row ${shaking ? "shake" : ""}`}
                onSubmit={handleSubmit}
              >
                <button
                  type="button"
                  className="dir-flip"
                  onClick={() => {
                    setState((prev) => ({
                      ...prev,
                      direction: prev.direction === "down" ? "up" : "down",
                      activeHint: null,
                    }));
                    setMessage(null);
                    inputRef.current?.focus();
                  }}
                  title={
                    state.direction === "down"
                      ? `Linking after ${topHead}. Click to link before ${bottomHead}.`
                      : `Linking before ${bottomHead}. Click to link after ${topHead}.`
                  }
                >
                  {state.direction === "down" ? "↓" : "↑"}
                </button>
                <input
                  ref={inputRef}
                  type="text"
                  className="tile-input"
                  value={input}
                  onChange={(e) => {
                    setInput(e.target.value);
                    if (message?.type === "error") setMessage(null);
                  }}
                  placeholder={
                    state.direction === "down"
                      ? `${topHead} ___`
                      : `___ ${bottomHead}`
                  }
                  autoComplete="off"
                  autoCorrect="off"
                  autoCapitalize="none"
                  spellCheck="false"
                  autoFocus
                />
              </form>
              <div className="wire" />
            </>
          )}

          {state.bottomChain.map((word, idx) => {
            const isEnd = idx === state.bottomChain.length - 1;
            const isHead = idx === 0;
            return (
              <React.Fragment key={`b-${idx}-${word}`}>
                {idx > 0 && <div className="wire" />}
                <button
                  type="button"
                  disabled={state.solved || isHead}
                  onClick={() => trimBottomFrom(idx)}
                  className={`tile ${isEnd ? "tile-anchor" : "tile-word"}`}
                >
                  {word}
                </button>
              </React.Fragment>
            );
          })}
        </div>

        {!state.solved && (
          <div className="controls">
            <div className="status-line">
              {message ? (
                <span className={`msg msg-${message.type}`}>{message.text}</span>
              ) : (
                <span className="msg msg-muted">
                  {currentSteps} {currentSteps === 1 ? "link" : "links"}
                </span>
              )}
            </div>
            <div className="tool-row">
              <button
                type="button"
                className="text-btn"
                onClick={handleUndo}
                disabled={!canUndo}
              >
                Undo
              </button>
              <span className="dot">·</span>
              <button type="button" className="text-btn" onClick={handleHint}>
                Hint
              </button>
              <span className="dot">·</span>
              <button
                type="button"
                className="text-btn"
                onClick={() => {
                  setState(createFreshState(puzzle));
                  setMessage(null);
                  inputRef.current?.focus();
                }}
                disabled={!canUndo}
              >
                Reset
              </button>
            </div>
          </div>
        )}

        {state.solved && score && (
          <div className="summary">
            <div className="summary-score">
              <strong>{score.name}</strong> · {currentSteps} links (Par{" "}
              {puzzle.par})
            </div>
            <div className="summary-actions">
              <button type="button" className="btn-solid" onClick={handleCopy}>
                {copied ? "Copied" : "Copy Score"}
              </button>
              <button
                type="button"
                className="btn-outline"
                onClick={switchToRandom}
              >
                Play Random
              </button>
            </div>
            <div className="par-line">
              Par {puzzle.par}:{" "}
              <span>{puzzle.optimalPath.join(" → ")}</span>
            </div>
          </div>
        )}
      </main>

      {showHelp && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowHelp(false);
          }}
        >
          <div className="modal">
            <h2>Chain</h2>
            <p>
              Connect the top word to the bottom word using compound words or
              everyday two-word phrases (like <code>snow ball</code>,{" "}
              <code>ball room</code>, <code>room service</code>).
            </p>
            <p>
              Type a word and press Enter. Click <code>↓</code> / <code>↑</code>{" "}
              to build from the other end, or click any word you placed to
              backtrack.
            </p>
            <button
              type="button"
              className="btn-solid"
              onClick={() => setShowHelp(false)}
            >
              Play
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
