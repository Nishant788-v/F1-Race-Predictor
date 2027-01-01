import { lazy, Suspense } from "react";
import type { AppRoute } from "../types";

const PaddockPage = lazy(() => import("./PaddockPage"));
const DashboardPage = lazy(() => import("./DashboardPage").then((module) => ({ default: module.DashboardPage })));
const StandingsPage = lazy(() => import("./StandingsPage").then((module) => ({ default: module.StandingsPage })));
const DriversPage = lazy(() => import("./DriversPage").then((module) => ({ default: module.DriversPage })));
const CircuitsPage = lazy(() => import("./DirectoryPages").then((module) => ({ default: module.CircuitsPage })));
const TeamsPage = lazy(() => import("./TeamsPage").then((module) => ({ default: module.TeamsPage })));
const DriverProfilePage = lazy(() => import("./DriverProfilePage").then((module) => ({ default: module.DriverProfilePage })));
const TeamProfilePage = lazy(() => import("./TeamProfilePage").then((module) => ({ default: module.TeamProfilePage })));
const CircuitProfilePage = lazy(() => import("./CircuitProfilePage").then((module) => ({ default: module.CircuitProfilePage })));
const NotFoundProfile = lazy(() => import("./ProfilePages").then((module) => ({ default: module.NotFoundProfile })));
const CalendarPage = lazy(() => import("./RacePages").then((module) => ({ default: module.CalendarPage })));
const ResultsPage = lazy(() => import("./ResultsPage").then((module) => ({ default: module.ResultsPage })));
const WhatIfPage = lazy(() => import("./FuturePages").then((module) => ({ default: module.WhatIfPage })));
const ComparisonPage = lazy(() => import("./ComparisonPage"));
const AnalyticsPage = lazy(() => import("./AnalyticsPage"));
const DataManagementPage = lazy(() => import("./DataManagementPage").then((module) => ({ default: module.DataManagementPage })));

type PageRouterProps = {
  route: AppRoute;
  onNavigateRoute: (route: AppRoute, replace?: boolean) => void;
};

function Route({ route, onNavigateRoute }: PageRouterProps) {
  if (route.page === "overview" && route.invalidPath) {
    return <section className="pp-wrap route-error">
      <h1>Page not found</h1><a href="#/overview">Return home</a>
    </section>;
  }
  switch (route.page) {
    case "paddock":
      return <PaddockPage key={route.story} slug={route.story} />;
    case "driver-standings":
      return <StandingsPage key="drivers" kind="drivers" />;
    case "constructor-standings":
      return <StandingsPage key="constructors" kind="constructors" />;
    case "drivers":
      if (route.invalidPath) {
        return <NotFoundProfile label="Driver" onNavigateRoute={onNavigateRoute} />;
      }
      if (route.driverNumber !== undefined) {
        return <DriverProfilePage driverNumber={route.driverNumber} onNavigateRoute={onNavigateRoute} />;
      }
      return <DriversPage />;
    case "teams":
      if (route.invalidPath) {
        return <NotFoundProfile label="Team" onNavigateRoute={onNavigateRoute} />;
      }
      if (route.teamId) {
        return <TeamProfilePage teamId={route.teamId} onNavigateRoute={onNavigateRoute} />;
      }
      return <TeamsPage />;
    case "circuits":
      if (route.invalidPath) {
        return <NotFoundProfile label="Circuit" onNavigateRoute={onNavigateRoute} />;
      }
      if (route.circuitId !== undefined) {
        return <CircuitProfilePage showHistory={route.showHistory} key={route.circuitId} season={route.season} circuitId={route.circuitId} onNavigateRoute={onNavigateRoute} />;
      }
      return <CircuitsPage />;
    case "calendar":
      return <CalendarPage season={route.season} />;
    case "results":
      return <ResultsPage selectedRound={route.invalidPath ? -1 : route.round} season={route.season} />;
    case "what-if":
      return <WhatIfPage />;
    case "comparison":
      return <ComparisonPage route={route} navigate={onNavigateRoute} />;
    case "analytics":
      return <AnalyticsPage />;
    case "data-management":
      return <DataManagementPage />;
    default:
      return <DashboardPage />;
  }
}

export function PageRouter({ route, onNavigateRoute }: PageRouterProps) {
  return (
    <Suspense fallback={<div className="route-loading" role="status">Loading race data…</div>}>
      <Route route={route} onNavigateRoute={onNavigateRoute} />
    </Suspense>
  );
}
