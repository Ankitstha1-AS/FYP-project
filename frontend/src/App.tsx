const TMDB_NOTICE = "This product uses the TMDB API but is not endorsed or certified by TMDB.";

export default function App(): JSX.Element {
  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      <main className="flex flex-1 flex-col items-center justify-center gap-2 p-8">
        <h1 className="text-4xl font-bold">CineMatch</h1>
        <p className="text-slate-300">Explainable movie recommendations — coming soon.</p>
      </main>
      <footer className="p-4 text-center text-xs text-slate-400">{TMDB_NOTICE}</footer>
    </div>
  );
}
