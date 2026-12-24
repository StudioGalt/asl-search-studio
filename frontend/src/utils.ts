export function formatTime(seconds: number): string {
  const clamped = Math.max(0, Math.floor(seconds));
  const hrs = Math.floor(clamped / 3600);
  const mins = Math.floor((clamped % 3600) / 60);
  const secs = clamped % 60;
  if (hrs > 0) {
    return `${hrs}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function confidenceBadge(conf: number, edited?: boolean): {
  label: string;
  className: string;
  needsReview: boolean;
} {
  if (edited) {
    return {
      label: "Reviewed",
      className: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
      needsReview: false,
    };
  }
  if (conf < 0.85) {
    return {
      label: `${Math.round(conf * 100)}% Review`,
      className: "bg-amber-500/15 text-amber-300 border-amber-500/40",
      needsReview: true,
    };
  }
  return {
    label: `${Math.round(conf * 100)}%`,
    className: "bg-sky-500/15 text-sky-300 border-sky-500/30",
    needsReview: false,
  };
}
