import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";

import { useRegister } from "../../api/auth";
import { errorMessage } from "../../api/client";
import { TextField } from "../../components/TextField";
import { useAuth } from "./AuthProvider";
import type { AuthRedirectState } from "./LoginPage";
import {
  PASSWORD_MAX,
  PASSWORD_MIN,
  validateDisplayName,
  validateEmail,
  validateNewPassword,
} from "./validation";

interface FieldErrors {
  email: string | null;
  password: string | null;
  displayName: string | null;
}

const NO_ERRORS: FieldErrors = { email: null, password: null, displayName: null };

export function RegisterPage(): JSX.Element {
  const { user, login } = useAuth();
  const register = useRegister();
  const navigate = useNavigate();
  const location = useLocation();
  const from = ((location.state ?? {}) as AuthRedirectState).from;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [errors, setErrors] = useState<FieldErrors>(NO_ERRORS);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Signing in right after registering sets `user`, which lands here.
  if (user) return <Navigate to={from ?? "/"} replace />;

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const next = {
      email: validateEmail(email),
      password: validateNewPassword(password),
      displayName: validateDisplayName(displayName),
    };
    setErrors(next);
    setFormError(null);
    if (next.email || next.password || next.displayName) return;

    setSubmitting(true);
    try {
      await register.mutateAsync({
        email: email.trim(),
        password,
        display_name: displayName.trim(),
      });
    } catch (error) {
      setFormError(errorMessage(error));
      setSubmitting(false);
      return;
    }
    try {
      await login({ email: email.trim(), password });
    } catch {
      // The account exists; only the automatic sign-in failed (e.g. rate limited).
      const state: AuthRedirectState = { from, notice: "Account created. Please sign in." };
      navigate("/login", { replace: true, state });
    }
  }

  return (
    <section className="mx-auto w-full max-w-sm">
      <h1 className="mb-6 text-2xl font-bold">Create an account</h1>
      <form
        noValidate
        onSubmit={(event) => void handleSubmit(event)}
        className="flex flex-col gap-4"
      >
        <TextField
          id="display_name"
          label="Display name"
          autoComplete="nickname"
          value={displayName}
          onChange={setDisplayName}
          error={errors.displayName}
        />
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
          autoComplete="new-password"
          value={password}
          onChange={setPassword}
          error={errors.password}
          hint={`${PASSWORD_MIN}–${PASSWORD_MAX} characters.`}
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
          {submitting ? "Creating account…" : "Create account"}
        </button>
      </form>
      <p className="mt-4 text-sm text-slate-300">
        Already have an account?{" "}
        <Link to="/login" state={{ from }} className="text-amber-300 underline">
          Sign in
        </Link>
      </p>
    </section>
  );
}
