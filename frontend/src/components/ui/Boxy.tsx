import { cx } from "./cx.ts";

/**
 * What Boxy is feeling. Moods carry meaning, not decoration: they mirror the
 * state of the reply (looking it up, sure of the answer, unsure, failed), so
 * the mascot is a second, glanceable signal next to the words.
 */
export type BoxyMood = "idle" | "wave" | "thinking" | "talking" | "happy" | "unsure" | "oops";

interface BoxyProps {
  mood?: BoxyMood;
  className?: string;
}

const BODY_MOTION: Partial<Record<BoxyMood, string>> = {
  thinking: "animate-boxy-bob",
  talking: "animate-boxy-bob",
  happy: "animate-boxy-hop",
  unsure: "animate-boxy-tilt",
  oops: "animate-boxy-shake",
};

const BLINKS: ReadonlySet<BoxyMood> = new Set(["wave", "thinking", "talking"]);
const FLAPS: ReadonlySet<BoxyMood> = new Set(["thinking"]);

const OUTLINE = "stroke-ink [stroke-linejoin:round] [stroke-linecap:round]";

function Eyes({ mood }: { mood: BoxyMood }) {
  if (mood === "happy") {
    return (
      <g className={cx(OUTLINE, "fill-none")} strokeWidth="2.6">
        <path d="M20 35q4-5 8 0" />
        <path d="M36 35q4-5 8 0" />
      </g>
    );
  }
  // Thinking: glancing up and to the side, as if searching a shelf.
  const lookUp = mood === "thinking";
  return (
    <g className={cx("fill-ink origin-self", BLINKS.has(mood) && "animate-boxy-blink")}>
      <ellipse cx={lookUp ? 25.5 : 24} cy={lookUp ? 31.5 : 34} rx="2.6" ry="3.4" />
      <ellipse cx={lookUp ? 41.5 : 40} cy={lookUp ? 31.5 : 34} rx="2.6" ry="3.4" />
    </g>
  );
}

function Brows({ mood }: { mood: BoxyMood }) {
  if (mood === "unsure") {
    return <path d="M36 27.5q4-3 8-1" className={cx(OUTLINE, "fill-none")} strokeWidth="2.2" />;
  }
  if (mood === "oops") {
    return (
      <g className={cx(OUTLINE, "fill-none")} strokeWidth="2.2">
        <path d="M20 28.5l7-2" />
        <path d="M44 28.5l-7-2" />
      </g>
    );
  }
  return null;
}

function Mouth({ mood }: { mood: BoxyMood }) {
  switch (mood) {
    case "happy":
    case "wave":
      return <path d="M26 42q6 8 12 0z" className={cx(OUTLINE, "fill-ink")} strokeWidth="2" />;
    case "talking":
      return (
        <ellipse
          cx="32"
          cy="44"
          rx="3.6"
          ry="3"
          className="origin-self animate-boxy-talk fill-ink"
        />
      );
    case "thinking":
      return <path d="M29 44.5l6-1.2" className={cx(OUTLINE, "fill-none")} strokeWidth="2.4" />;
    case "unsure":
      return (
        <path
          d="M25 44.5q2-2 4.5 0t4.5 0 4.5 0"
          className={cx(OUTLINE, "fill-none")}
          strokeWidth="2.4"
        />
      );
    case "oops":
      return <ellipse cx="32" cy="44.5" rx="2.6" ry="3" className="fill-ink" />;
    case "idle":
      return <path d="M27 43q5 4.5 10 0" className={cx(OUTLINE, "fill-none")} strokeWidth="2.4" />;
  }
}

/**
 * Boxy, the help desk's cardboard mascot, drawn in SVG so it inherits the
 * theme tokens and animates with CSS only (the CSP forbids inline styles).
 * Always decorative: the words around it carry the meaning for screen readers.
 */
export function Boxy({ mood = "idle", className = "size-10" }: BoxyProps) {
  const cheeks = mood === "happy" || mood === "wave";
  return (
    <svg
      viewBox="-4 0 72 64"
      aria-hidden="true"
      focusable="false"
      className={cx("shrink-0 overflow-visible", className)}
    >
      <ellipse cx="32" cy="60.5" rx="19" ry="2.5" className="fill-ink opacity-15" />
      <g className={cx("origin-self-bottom", BODY_MOTION[mood])}>
        {/* Lid flaps: they flutter while Boxy rummages for an answer. */}
        <polygon
          points="10,20 3,11 27,11 32,20"
          strokeWidth="2.6"
          className={cx(
            OUTLINE,
            "origin-self-bottom-right fill-cardboard-dark",
            FLAPS.has(mood) && "animate-boxy-flap-left",
          )}
        />
        <polygon
          points="54,20 61,11 37,11 32,20"
          strokeWidth="2.6"
          className={cx(
            OUTLINE,
            "origin-self-bottom-left fill-cardboard-dark",
            FLAPS.has(mood) && "animate-boxy-flap-right",
          )}
        />
        <rect
          x="10"
          y="20"
          width="44"
          height="36"
          rx="4"
          strokeWidth="2.8"
          className={cx(OUTLINE, "fill-cardboard")}
        />
        <rect x="28.5" y="20" width="7" height="7.5" rx="1" className="fill-tape" />
        {cheeks && (
          <g className="fill-blush opacity-60">
            <circle cx="18" cy="41.5" r="3" />
            <circle cx="46" cy="41.5" r="3" />
          </g>
        )}
        <Brows mood={mood} />
        <Eyes mood={mood} />
        <Mouth mood={mood} />
        {mood === "wave" && (
          <g className="origin-self-bottom-left animate-boxy-wave">
            <path d="M53 40q8-3 8-13" strokeWidth="2.8" className={cx(OUTLINE, "fill-none")} />
            <circle
              cx="61"
              cy="24.5"
              r="3.4"
              strokeWidth="2.2"
              className={cx(OUTLINE, "fill-cardboard")}
            />
          </g>
        )}
      </g>
    </svg>
  );
}
