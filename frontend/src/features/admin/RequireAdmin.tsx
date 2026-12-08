import type { ReactNode } from "react";
import { Navigate } from "react-router";

import type { Session } from "../../api/schemas.ts";
import { Skeleton } from "../../components/ui/Skeleton.tsx";
import { useSession } from "./hooks.ts";

/** Renders its children only for a signed-in admin; otherwise sends them to sign-in. */
export function RequireAdmin({ children }: { children: (session: Session) => ReactNode }) {
  const session = useSession();

  if (session.isPending) {
    return (
      <div
        aria-busy="true"
        aria-label="Checking your session"
        className="mx-auto max-w-5xl space-y-4 p-6"
      >
        <Skeleton className="h-10 w-1/3" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (session.data) return children(session.data);
  // Signed out, expired, or the check failed: sign-in explains what's wrong.
  return <Navigate to="/admin/login" replace />;
}
