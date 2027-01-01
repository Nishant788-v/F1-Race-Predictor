import { useCallback, useEffect, useRef, useState } from "react";
import type { AppRoute, PageId } from "../types";

const VALID_PAGES = new Set<PageId>([
  "overview", "driver-standings", "constructor-standings", "drivers", "teams", "circuits",
  "calendar", "results", "paddock", "what-if", "comparison", "analytics", "data-management",
]);

type PodiumHistoryState = { podiumPredict?: true; depth?: number };

export function routeFromHash(hash: string): AppRoute {
  const path = hash.replace(/^#\/?/, "").replace(/\/$/, "");
  if (!path) return { page: "overview" };
  const segments = path.split("/");
  const page = segments[0] as PageId;
  if (!VALID_PAGES.has(page) || segments.includes("")) return { page: "overview", invalidPath: path };
  if (page === "paddock" && segments.length > 1) return { page, story: segments.slice(1).join("/") };
  if (page === "calendar" && segments.length === 2) return { page, season: segments[1] };
  if (page === "results" && segments.length === 3 && /^\d{4}$/.test(segments[1]) && /^\d+$/.test(segments[2])) {
    return { page, season: segments[1], round: Number(segments[2]) };
  }
  if (page === "results" && segments.length === 2 && /^\d+$/.test(segments[1])) {
    return { page, round: Number(segments[1]) };
  }
  if (page === "results" && segments.length > 1) return { page, invalidPath: segments.slice(1).join("/") };
  if (page === "comparison" && segments.length >= 5 && segments.length <= 7) {
    const [, left, right, season, circuit, view, detail] = segments;
    return { page, season, comparison: { left, right, circuit, view, detail } };
  }
  if ((page === "drivers" || page === "comparison") && segments.length > 1) {
    if (segments.length === 2 && /^\d+$/.test(segments[1])) {
      return { page, driverNumber: Number(segments[1]) };
    }
    return { page, invalidPath: segments.slice(1).join("/") };
  }
  if (page === "teams" && segments.length > 1) {
    if (segments.length === 2) {
      try {
        return { page, teamId: decodeURIComponent(segments[1]) };
      } catch {
        return { page, invalidPath: segments[1] };
      }
    }
    return { page, invalidPath: segments.slice(1).join("/") };
  }
  if (page === "circuits" && segments.length > 1) {
    const showHistory = segments.length === 4 && segments[3] === "history";
    if ((segments.length === 3 || showHistory) && /^\d+$/.test(segments[1]) && /^\d{4}$/.test(segments[2])) {
      return { page, circuitId: Number(segments[1]), season: segments[2], showHistory };
    }
    if (segments.length === 2 && /^\d+$/.test(segments[1])) {
      return { page, circuitId: Number(segments[1]) };
    }
    return { page, invalidPath: segments.slice(1).join("/") };
  }
  return segments.length > 1 ? { page: "overview", invalidPath: path } : { page };
}

function routeFromLocation() {
  return routeFromHash(window.location.hash);
}

export function hashForRoute(route: AppRoute) {
  if (route.page === "overview" && route.invalidPath) return "#/" + route.invalidPath;
  if (route.page === "comparison" && route.comparison) {
    const { left, right, circuit, view, detail } = route.comparison;
    return ["#", "comparison", left, right, route.season, circuit, view, detail].filter(Boolean).join("/");
  }
  if (route.page === "paddock" && route.story) return "#/paddock/" + route.story;
  if (route.invalidPath) return `#/${route.page}/${route.invalidPath}`;
  if (route.page === "calendar" && route.season) return `#/calendar/${route.season}`;
  if (route.page === "results" && route.round !== undefined) {
    return route.season ? `#/results/${route.season}/${route.round}` : `#/results/${route.round}`;
  }
  if ((route.page === "drivers" || route.page === "comparison") && route.driverNumber !== undefined) return `#/${route.page}/${route.driverNumber}`;
  if (route.page === "teams" && route.teamId) return `#/teams/${encodeURIComponent(route.teamId)}`;
  if (route.page === "circuits" && route.circuitId !== undefined) return `#/circuits/${route.circuitId}${route.season ? "/" + route.season : ""}${route.showHistory ? "/history" : ""}`;
  return `#/${route.page}`;
}

export function useAppNavigation() {
  const [route, setRoute] = useState<AppRoute>(routeFromLocation);
  const lastDepth = useRef(0);

  useEffect(() => {
    const state = window.history.state as PodiumHistoryState | null;
    if (!state?.podiumPredict) {
      window.history.replaceState({ podiumPredict: true, depth: 0 }, "", hashForRoute(routeFromLocation()));
    } else {
      lastDepth.current = state.depth ?? 0;
    }

    const synchroniseRoute = () => {
      const currentState = window.history.state as PodiumHistoryState | null;
      if (!currentState?.podiumPredict) {
        lastDepth.current += 1;
        window.history.replaceState({ podiumPredict: true, depth: lastDepth.current }, "", hashForRoute(routeFromLocation()));
      } else {
        lastDepth.current = currentState.depth ?? 0;
      }
      setRoute(routeFromLocation());
    };
    window.addEventListener("popstate", synchroniseRoute);
    window.addEventListener("hashchange", synchroniseRoute);
    return () => {
      window.removeEventListener("popstate", synchroniseRoute);
      window.removeEventListener("hashchange", synchroniseRoute);
    };
  }, []);

  const navigateRoute = useCallback((nextRoute: AppRoute, replace = false) => {
    const nextHash = hashForRoute(nextRoute);
    if (nextHash === hashForRoute(route)) {
      window.scrollTo({ top: 0, behavior: "instant" });
      return;
    }
    const currentState = window.history.state as PodiumHistoryState | null;
    const nextState: PodiumHistoryState = {
      podiumPredict: true,
      depth: replace ? (currentState?.depth ?? 0) : (currentState?.depth ?? 0) + 1,
    };
    if (replace) window.history.replaceState(nextState, "", nextHash);
    else window.history.pushState(nextState, "", nextHash);
    // Save the previous scroll position before moving to the new page.
    window.scrollTo({ top: 0, behavior: "instant" });
    document.getElementById("main")?.focus({ preventScroll: true });
    lastDepth.current = nextState.depth ?? 0;
    setRoute(nextRoute);
  }, [route]);

  useEffect(() => {
    const interceptHashLink = (event: MouseEvent) => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const target = event.target;
      if (!(target instanceof Element)) return;
      const link = target.closest<HTMLAnchorElement>('a[href^="#/"]');
      const href = link?.getAttribute("href");
      if (!link || !href) return;
      event.preventDefault();
      navigateRoute(routeFromHash(href));
    };
    document.addEventListener("click", interceptHashLink);
    return () => document.removeEventListener("click", interceptHashLink);
  }, [navigateRoute]);

  const goBack = useCallback(() => {
    const state = window.history.state as PodiumHistoryState | null;
    if (state?.podiumPredict && (state.depth ?? 0) > 0) {
      window.history.back();
      return;
    }
    navigateRoute({ page: "overview" }, true);
  }, [navigateRoute]);

  return { route, page: route.page, navigateRoute, goBack };
}
