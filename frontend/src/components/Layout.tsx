import { Link, NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../features/auth/AuthProvider";

const TMDB_NOTICE = "This product uses the TMDB API but is not endorsed or certified by TMDB.";

const navLinkClass = ({ isActive }: { isActive: boolean }): string =>
  `rounded px-2 py-1 hover:text-amber-300 focus-visible:outline-2 focus-visible:outline-amber-400 ${isActive ? "text-amber-300" : "text-slate-200"}`;

function UserMenu(): JSX.Element | null {
  const { user, isLoading, logout } = useAuth();
  if (isLoading) return null;
  if (!user) {
    return (
      <div className="flex items-center gap-2">
        <NavLink to="/login" className={navLinkClass}>
          Sign in
        </NavLink>
        <NavLink to="/register" className={navLinkClass}>
          Create account
        </NavLink>
      </div>
    );
  }
  return (
    <div className="flex items-center gap-3">
      <span className="text-sm text-slate-300">
        Signed in as <span className="font-semibold text-slate-100">{user.display_name}</span>
      </span>
      <button
        type="button"
        onClick={() => void logout()}
        className="rounded-md border border-slate-600 px-3 py-1 text-sm text-slate-100 hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-amber-400"
      >
        Log out
      </button>
    </div>
  );
}

export function Layout(): JSX.Element {
  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-3">
          <div className="flex items-center gap-4">
            <Link
              to="/"
              className="text-xl font-bold text-slate-100 focus-visible:outline-2 focus-visible:outline-amber-400"
            >
              CineMatch
            </Link>
            <nav aria-label="Main">
              <NavLink to="/" end className={navLinkClass}>
                Browse
              </NavLink>
            </nav>
          </div>
          <UserMenu />
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
        <Outlet />
      </main>
      <footer className="p-4 text-center text-xs text-slate-400">{TMDB_NOTICE}</footer>
    </div>
  );
}
