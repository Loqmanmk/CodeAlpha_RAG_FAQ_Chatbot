import { useState } from "react";
import { Navigate, useNavigate } from "react-router";

import { Button } from "../../components/ui/Button.tsx";
import { TextField } from "../../components/ui/Field.tsx";
import { LogoMark } from "../../components/ui/icons.tsx";
import { useLogin, useSession } from "./hooks.ts";

export function AdminLoginPage() {
  const session = useSession();
  const login = useLogin();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [missing, setMissing] = useState<{ username?: string; password?: string }>({});

  if (session.data) return <Navigate to="/admin" replace />;

  const onSubmit = (event: { preventDefault: () => void }) => {
    event.preventDefault();
    const problems = {
      ...(username.trim() ? {} : { username: "Enter your username." }),
      ...(password ? {} : { password: "Enter your password." }),
    };
    setMissing(problems);
    if (Object.keys(problems).length > 0) return;
    login.mutate(
      { username: username.trim(), password },
      {
        onSuccess: () => {
          void navigate("/admin", { replace: true });
        },
      },
    );
  };

  return (
    <main className="grid min-h-dvh place-items-center bg-surface px-4 text-fg">
      <div className="w-full max-w-sm animate-enter rounded-bubble border border-border bg-surface-raised p-6 shadow-raised sm:p-8">
        <div className="mb-6 flex flex-col items-center text-center">
          <LogoMark className="size-10" />
          <h1 className="mt-4 text-heading font-semibold tracking-tight">Admin sign in</h1>
          <p className="mt-1 text-small text-fg-muted">Manage the answers the assistant gives.</p>
        </div>
        <form noValidate onSubmit={onSubmit} className="space-y-4">
          <TextField
            label="Username"
            autoComplete="username"
            value={username}
            onChange={(e) => {
              setUsername(e.target.value);
            }}
            error={missing.username}
          />
          <TextField
            label="Password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
            }}
            error={missing.password}
          />
          {login.error && (
            <p role="alert" className="rounded-control bg-danger-soft px-3 py-2 text-small text-fg">
              {login.error.message}
            </p>
          )}
          <Button type="submit" variant="primary" className="w-full" disabled={login.isPending}>
            {login.isPending ? "Signing in…" : "Sign in"}
          </Button>
        </form>
      </div>
    </main>
  );
}
