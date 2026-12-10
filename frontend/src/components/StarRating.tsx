import { useRef, useState, type KeyboardEvent } from "react";

export const MIN_SCORE = 0.5;
export const MAX_SCORE = 5;
const STEP = 0.5;
const STARS = [1, 2, 3, 4, 5];

interface StarRatingProps {
  /** Current score (0.5–5.0), or `null` when unrated. */
  value: number | null;
  /** Called with the chosen score. Required unless `readOnly`. */
  onChange?: (score: number) => void;
  readOnly?: boolean;
  disabled?: boolean;
  /** Accessible name of the widget. */
  label?: string;
}

function clamp(score: number): number {
  return Math.min(MAX_SCORE, Math.max(MIN_SCORE, score));
}

/** How much of star `star` (1–5) is filled for `score`: 0, 50 or 100 percent. */
function fillPercent(star: number, score: number): number {
  if (score >= star) return 100;
  if (score >= star - STEP) return 50;
  return 0;
}

function Star({ fill }: { fill: number }): JSX.Element {
  return (
    <span aria-hidden="true" className="relative block h-8 w-8 text-3xl leading-8 select-none">
      <span className="absolute inset-0 text-slate-600">★</span>
      <span
        className="absolute inset-0 overflow-hidden text-amber-400"
        style={{ width: `${fill}%` }}
      >
        ★
      </span>
    </span>
  );
}

/**
 * Five stars with half-star precision. Follows the ARIA radio-group pattern: each half star is
 * a radio ("Rate 3.5 out of 5"); Tab enters the group, arrow keys move and select, Home/End
 * jump to the ends. `readOnly` renders a single labelled image instead.
 */
export function StarRating({
  value,
  onChange,
  readOnly = false,
  disabled = false,
  label = "Your rating",
}: StarRatingProps): JSX.Element {
  const groupRef = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const shown = hover ?? value ?? 0;

  if (readOnly) {
    return (
      <div
        role="img"
        aria-label={value === null ? "Not rated" : `Rated ${value} out of 5`}
        className="flex"
      >
        {STARS.map((star) => (
          <Star key={star} fill={fillPercent(star, value ?? 0)} />
        ))}
      </div>
    );
  }

  function select(score: number): void {
    if (disabled) return;
    onChange?.(score);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLSpanElement>, current: number): void {
    let next: number;
    switch (event.key) {
      case "ArrowRight":
      case "ArrowUp":
        next = clamp(current + STEP);
        break;
      case "ArrowLeft":
      case "ArrowDown":
        next = clamp(current - STEP);
        break;
      case "Home":
        next = MIN_SCORE;
        break;
      case "End":
        next = MAX_SCORE;
        break;
      case " ":
      case "Enter":
        next = current;
        break;
      default:
        return;
    }
    event.preventDefault();
    groupRef.current?.querySelector<HTMLElement>(`[data-score="${next}"]`)?.focus();
    select(next);
  }

  // Roving tab stop: the checked radio, or the first one when unrated.
  const tabStop = value ?? MIN_SCORE;

  return (
    <div
      ref={groupRef}
      role="radiogroup"
      aria-label={label}
      aria-disabled={disabled || undefined}
      onMouseLeave={() => setHover(null)}
      className={`flex ${disabled ? "opacity-60" : ""}`}
    >
      {STARS.map((star) => (
        <span key={star} className="relative">
          <Star fill={fillPercent(star, shown)} />
          {[star - STEP, star].map((score, half) => (
            <span
              key={score}
              role="radio"
              data-score={score}
              aria-checked={value === score}
              aria-label={`Rate ${score} out of 5`}
              tabIndex={score === tabStop ? 0 : -1}
              onClick={() => select(score)}
              onKeyDown={(event) => handleKeyDown(event, score)}
              onMouseEnter={() => !disabled && setHover(score)}
              className={`absolute inset-y-0 w-1/2 cursor-pointer rounded-sm focus-visible:outline-2 focus-visible:outline-amber-300 ${half === 0 ? "left-0" : "right-0"} ${disabled ? "cursor-not-allowed" : ""}`}
            />
          ))}
        </span>
      ))}
    </div>
  );
}
