import type { AppRoute } from "../types";

type ProfileNavigation = { onNavigateRoute: (route: AppRoute) => void };

export function NotFoundProfile({ label, onNavigateRoute }: { label: string } & ProfileNavigation) {
  return <section className="profile-not-found"><p className="kicker">Profile unavailable</p><h1>{label} not found</h1><p>The requested profile does not exist in the current 2026 snapshot.</p><button type="button" className="text-link" onClick={() => onNavigateRoute({ page: "overview" })}>Return home</button></section>;
}
