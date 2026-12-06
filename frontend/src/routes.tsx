import { Link, Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { LoginPage } from "./features/auth/LoginPage";
import { RegisterPage } from "./features/auth/RegisterPage";
import { CataloguePage } from "./features/catalog/CataloguePage";
import { MoviePage } from "./features/movie/MoviePage";

function NotFoundPage(): JSX.Element {
  return (
    <section className="flex flex-col items-start gap-3">
      <h1 className="text-2xl font-bold">Page not found</h1>
      <Link to="/" className="text-amber-300 underline">
        Back to the catalogue
      </Link>
    </section>
  );
}

export function AppRoutes(): JSX.Element {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<CataloguePage />} />
        <Route path="movies/:id" element={<MoviePage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
