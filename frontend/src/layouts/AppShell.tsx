import { ChevronDown, Menu, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { currentSeason, updateMetadata } from "../data/projectData";
import type { Theme } from "../hooks/useTheme";
import type { PageId } from "../types";
import { SiteFooter } from "./SiteFooter";

const labels: Record<PageId, string> = {
  overview: "Home", "driver-standings": "Driver standings", "constructor-standings": "Constructor standings",
  drivers: "Drivers", teams: "Teams", circuits: "Circuits", calendar: "Calendar", results: "Results", paddock: "Paddock",
  analytics: "Analytics", comparison: "Driver comparison", "data-management": "Data status", "what-if": "What-if (planned)",
};
const primary: PageId[] = ["overview", "driver-standings", "drivers", "teams", "circuits", "calendar", "results", "paddock"];
const more: PageId[] = ["constructor-standings", "comparison", "analytics", "data-management", "what-if"];

export function Brand() {
  return <a href="#/overview" className="pp-brand" aria-label="PodiumPredict home">
    <svg aria-hidden="true" viewBox="0 0 59 36">
      <path fill="currentColor" d="M1 34 13 2h25L34 12H20l-8 22zm17 0 6-16h14l3-8h14l-7 18H32l-2 6z" />
    </svg>
    PodiumPredict
  </a>;
}

type AppShellProps = {
  currentPage: PageId;
  onGoBack: () => void;
  onReplayIntro: () => void;
  theme: Theme;
  onToggleTheme: () => void;
  children: ReactNode;
};

export function AppShell({ currentPage, onGoBack, onReplayIntro, theme, onToggleTheme, children }: AppShellProps) {
  const home = currentPage === "overview";
  const competition = ["driver-standings", "constructor-standings", "results", "drivers", "teams", "circuits", "calendar", "paddock", "comparison", "analytics", "data-management"].includes(currentPage);
  const [scrolled, setScrolled] = useState(() => window.scrollY > 24);
  const [expanded, setExpanded] = useState(false);
  const disclosure = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const mobile = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const scroll = () => setScrolled(window.scrollY > 24);
    const desktop = window.matchMedia("(min-width: 1011px)");
    const close = () => {
      mobile.current?.close();
      setExpanded(false);
    };
    window.addEventListener("scroll", scroll, { passive: true });
    window.addEventListener("popstate", close);
    desktop.addEventListener("change", close);
    return () => {
      window.removeEventListener("scroll", scroll);
      window.removeEventListener("popstate", close);
      desktop.removeEventListener("change", close);
    };
  }, []);

  useEffect(() => {
    if (!expanded) return;
    const outside = (event: Event) => {
      if (!disclosure.current?.contains(event.target as Node)) setExpanded(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setExpanded(false);
        trigger.current?.focus();
      }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [expanded]);

  const link = (page: PageId, label = labels[page]) => (
    <a key={page} href={`#/${page}`} aria-current={page === currentPage ? "page" : undefined}
      className={label === "Standings" && currentPage === "constructor-standings" ? "pp-current" : undefined}>{label}</a>
  );
  const actions = <>
    {more.map((page) => link(page))}
    <button onClick={onToggleTheme}>Switch to {theme === "light" ? "dark" : "light"} theme</button>
    <button onClick={onReplayIntro}>Replay intro</button>
    <button onClick={onGoBack}>Go back</button>
  </>;

  return <div className="site-shell">
    <a className="pp-skip" href="#main" onClick={(event) => {
      event.preventDefault();
      document.getElementById("main")?.focus();
    }}>Skip to content</a>
    <header className={`pp-header ${home ? "pp-overlay" : ""} ${!home || scrolled ? "pp-solid" : ""}`}>
      <div className="pp-wrap pp-bar">
        <Brand />
        <nav className="pp-primary" aria-label="Main">
          {primary.map((page) => link(page, page === "driver-standings" ? "Standings" : labels[page]))}
          <div ref={disclosure}>
            <button ref={trigger} aria-expanded={expanded} aria-controls="pp-more"
              className={more.includes(currentPage) && currentPage !== "constructor-standings" ? "pp-current" : ""} onClick={() => setExpanded(!expanded)}>
              More <ChevronDown size={14} aria-hidden="true" />
            </button>
            <div id="pp-more" className="pp-options" hidden={!expanded} onClick={() => {
              setExpanded(false);
              trigger.current?.focus();
            }}>{actions}</div>
          </div>
        </nav>
        <a className="pp-season" href="#/data-management">{currentSeason} <span>/</span> R{updateMetadata.round}</a>
        <button className="pp-menu" aria-haspopup="dialog" aria-controls="pp-drawer"
          onClick={() => mobile.current?.showModal()}>Menu <Menu size={20} /></button>
      </div>
      <dialog ref={mobile} id="pp-drawer" aria-label="Site navigation"
        onClick={(event) => {
          if (event.target === mobile.current || (event.target as Element).closest("button,a")) mobile.current?.close();
        }}>
        <div className="pp-drawer-inner">
          <div className="pp-bar"><Brand /><button aria-label="Close navigation"><X /></button></div>
          <nav className="pp-options" aria-label="Mobile">
            {primary.map((page) => link(page))}
            {actions}
          </nav>
        </div>
      </dialog>
    </header>
    <main id="main" tabIndex={-1} className={home ? "pp-home" : competition ? "pp-competition" : "content-shell"}>
      {home || competition ? children : <>
        <div className="section-crumb">Formula 1 data <span>/</span> {labels[currentPage]}</div>
        <div className="page-content">{children}</div>
      </>}
    </main>
    <SiteFooter brand={<Brand />} links={primary.concat(more).map((page) => link(page))} />
  </div>;
}
