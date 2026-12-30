import { lazy, Suspense } from "react";
import type { AppRoute } from "../types";

const DashboardPage = lazy(() => import("./DashboardPage").then((module) => ({ default: module.DashboardPage })));
const StandingsPage = lazy(() => import("./StandingsPage").then((module) => ({ default: module.StandingsPage })));
const DriversPage = lazy(() => import("./DirectoryPages").then((module) => ({ default: module.DriversPage })));
const CircuitsPage = lazy(() => import("./DirectoryPages").then((module) => ({ default: module.CircuitsPage })));
const TeamsPage = lazy(() => import("./TeamsPage").then((module) => ({ default: module.TeamsPage })));
const DriverProfilePage = lazy(() => import("./ProfilePages").then((module) => ({ default: module.DriverProfilePage })));
const TeamProfilePage = lazy(() => import("./ProfilePages").then((module) => ({ default: module.TeamProfilePage })));
const CircuitProfilePage = lazy(() => import("./ProfilePages").then((module) => ({ default: module.CircuitProfilePage })));
const NotFoundProfile = lazy(() => import("./ProfilePages").then((module) => ({ default: module.NotFoundProfile })));
const CalendarPage = lazy(() => import("./RacePages").then((module) => ({ default: module.CalendarPage })));
const ResultsPage = lazy(() => import("./RacePages").then((module) => ({ default: module.ResultsPage })));
const WhatIfPage = lazy(() => import("./FuturePages").then((module) => ({ default: module.WhatIfPage })));
const ComparisonPage = lazy(() => import("./FuturePages").then((module) => ({ default: module.ComparisonPage })));
const AnalyticsPage = lazy(() => import("./FuturePages").then((module) => ({ default: module.AnalyticsPage })));
const DataManagementPage = lazy(() => import("./DataManagementPage").then((module) => ({ default: module.DataManagementPage })));

type PageRouterProps = {
  route: AppRoute;
  onNavigateRoute: (route: AppRoute, replace?: boolean) => void;
};

function Route({ route, onNavigateRoute }: PageRouterProps) {
  switch (route.page) {
    case "driver-standings":
      return <StandingsPage kind="drivers" onNavigateRoute={onNavigateRoute} />;
    case "constructor-standings":
      return <StandingsPage kind="constructors" onNavigateRoute={onNavigateRoute} />;
    case "drivers":
      if (route.invalidPath) {
        return <NotFoundProfile label="Driver" onNavigateRoute={onNavigateRoute} />;
      }
      if (route.driverNumber !== undefined) {
        return <DriverProfilePage driverNumber={route.driverNumber} onNavigateRoute={onNavigateRoute} />;
      }
      return <DriversPage onNavigateRoute={onNavigateRoute} />;
    case "teams":
      if (route.invalidPath) {
        return <NotFoundProfile label="Team" onNavigateRoute={onNavigateRoute} />;
      }
      if (route.teamId) {
        return <TeamProfilePage teamId={route.teamId} onNavigateRoute={onNavigateRoute} />;
      }
      return <TeamsPage onNavigateRoute={onNavigateRoute} />;
    case "circuits":
      if (route.invalidPath) {
        return <NotFoundProfile label="Circuit" onNavigateRoute={onNavigateRoute} />;
      }
      if (route.circuitId !== undefined) {
        return <CircuitProfilePage circuitId={route.circuitId} onNavigateRoute={onNavigateRoute} />;
      }
      return <CircuitsPage onNavigateRoute={onNavigateRoute} />;
    case "calendar":
      return <CalendarPage />;
    case "results":
      return <ResultsPage selectedRound={route.round} onSelect={(round) => onNavigateRoute({ page: "results", round })} />;
    case "what-if":
      return <WhatIfPage />;
    case "comparison":
      return <ComparisonPage />;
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
    <Suspense fallback={<div className="route-loading">Loading race data…</div>}>
      <Route route={route} onNavigateRoute={onNavigateRoute} />
    </Suspense>
  );
}
