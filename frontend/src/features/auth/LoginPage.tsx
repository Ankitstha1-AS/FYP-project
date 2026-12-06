import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";

import { errorMessage } from "../../api/client";
import { TextField } from "../../components/TextField";
import { useAuth } from "./AuthProvider";
import { validateEmail } from "./validation";

/** Router state other pages pass to /login and /register. */
export interface AuthRedirectState {
  /** Where to go after signing in (path + search). */
  from?: string;
  /** A message to show above the form, e.g. after registering. */
  notice?: string;
}

interface FieldErrors {
  email: string | null;
  password: string | null;
}

export function LoginPage(): JSX.Element {
  const { user, login } = useAuth();
  const location = useLocation();
  const state = (location.state ?? {}) as AuthRedirectState;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({ email: null, password: null });
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Covers both "already signed in" and "just signed in".
  if (user) return <Navigate to={state.from ?? "/"} replace />;

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const next = {
      email: validateEmail(email),
      password: password ? null : "Enter your password.",
    };
    setErrors(next);
    setFormError(null);
    if (next.email || next.password) return;

    setSubmitting(true);
    try {
      await login({ email: email.trim(), password });
    } catch (error) {
      setFormError(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mx-auto w-full max-w-sm">
      <h1 className="mb-6 text-2xl font-bold">Sign in</h1>
      {state.notice && (
        <p role="status" className="mb-4 rounded-md bg-emerald-950 p-3 text-sm text-emerald-200">
          {state.notice}
        </p>
      )}
      <form
        noValidate
        onSubmit={(event) => void handleSubmit(event)}
        className="flex flex-col gap-4"
      >
        <TextField
          id="email"
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={setEmail}
          error={errors.email}
        />
        <TextField
          id="password"
          label="Password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
          error={errors.password}
        />
        {formError && (
          <p role="alert" className="rounded-md bg-red-950 p-3 text-sm text-red-200">
            {formError}
          </p>
        )}
        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-amber-400 px-4 py-2 font-semibold text-slate-950 hover:bg-amber-300 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-400 disabled:opacity-60"
        >
          {submitting ? "Signing in…" : "Sign in"}
        </button>
      </form>
      <p className="mt-4 text-sm text-slate-300">
        New to CineMatch?{" "}
        <Link to="/register" state={{ from: state.from }} className="text-amber-300 underline">
          Create an account
        </Link>
      </p>
    </section>
  );
}
