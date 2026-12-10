const TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342";

interface PosterProps {
  title: string;
  posterPath: string | null;
  className?: string;
}

function initials(title: string): string {
  const words = title.match(/[\p{L}\p{N}]+/gu) ?? [];
  return words
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join("");
}

/** TMDB poster (2:3), or a neutral tile with the title's initials until posters are cached. */
export function Poster({ title, posterPath, className = "" }: PosterProps): JSX.Element {
  const frame = `aspect-[2/3] w-full rounded-md ${className}`;
  if (posterPath) {
    return (
      <img
        src={`${TMDB_IMAGE_BASE}${posterPath}`}
        alt={`Poster for ${title}`}
        loading="lazy"
        className={`${frame} bg-slate-800 object-cover`}
      />
    );
  }
  return (
    <div
      aria-hidden="true"
      className={`${frame} flex items-center justify-center bg-slate-800 text-3xl font-bold text-slate-300`}
    >
      {initials(title)}
    </div>
  );
}
