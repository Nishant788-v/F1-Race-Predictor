import { ArrowLeft, ChevronDown, Menu, Moon, Sun, UserRound, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import type { Theme } from "../hooks/useTheme";
import type { PageDefinition, PageId } from "../types";

export const pages: PageDefinition[] = [
  { id: "overview", label: "Home", description: "Race archive and season context" },
  { id: "calendar", label: "Schedule", description: "Scheduled Grand Prix calendar" },
  { id: "results", label: "Results", description: "Completed-race classifications" },
  { id: "driver-standings", label: "Driver standings", description: "Generated Jolpica standings snapshot" },
  { id: "constructor-standings", label: "Constructor standings", description: "Generated constructor snapshot" },
  { id: "drivers", label: "Drivers", description: "Current season driver directory" },
  { id: "teams", label: "Teams", description: "Current constructor directory" },
  { id: "circuits", label: "Circuits", description: "Local circuit dataset" },
  { id: "analytics", label: "Analytics", description: "Available championship views" },
  { id: "what-if", label: "What-if predictor", description: "Planned prediction interface" },
  { id: "comparison", label: "Driver comparison", description: "Actual snapshot metrics" },
  { id: "data-management", label: "Data management", description: "Jolpica update status" },
];

const standingsPages: PageId[] = ["driver-standings", "constructor-standings"];
const explorePages: PageId[] = ["drivers", "teams", "circuits"];
const mobileDiscoverPages: PageId[] = [...explorePages, "analytics", "what-if", "comparison", "data-management"];

type AppShellProps = {
  currentPage: PageId;
  onNavigate: (page: PageId) => void;
  onGoBack: () => void;
  onReplayIntro: () => void;
  theme: Theme;
  onToggleTheme: () => void;
  children: ReactNode;
};

export function AppShell({ currentPage, onNavigate, onGoBack, onReplayIntro, theme, onToggleTheme, children }: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openMenu, setOpenMenu] = useState<"standings" | "explore" | null>(null);
  const standingsMenuRef = useRef<HTMLDivElement | null>(null);
  const exploreMenuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!openMenu) return;

    const handleOutsidePointer = (event: PointerEvent) => {
      const target = event.target as Node | null;
      if (
        target &&
        !standingsMenuRef.current?.contains(target) &&
        !exploreMenuRef.current?.contains(target)
      ) {
        setOpenMenu(null);
      }
    };

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpenMenu(null);
    };

    document.addEventListener("pointerdown", handleOutsidePointer);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("pointerdown", handleOutsidePointer);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [openMenu]);

  const navigate = (page: PageId) => {
    onNavigate(page);
    setOpenMenu(null);
    setMobileOpen(false);
  };
  const isActive = (page: PageId) => currentPage === page;
  const groupActive = (items: PageId[]) => items.includes(currentPage);
  const link = (page: PageId, mobile = false) => <button key={page} type="button" onClick={() => navigate(page)} className={`${mobile ? "mobile-nav-link" : "nav-link"} ${isActive(page) ? "nav-active" : ""}`} aria-current={isActive(page) ? "page" : undefined}>{pages.find((entry) => entry.id === page)?.label}{page === "what-if" ? <em>Coming soon</em> : null}</button>;

  return (
    <div className="site-shell">
      <header className="site-header">
        <button className="brand-lockup" type="button" onClick={() => navigate("overview")} aria-label="PodiumPredict home">
          <span className="brand-mark">P</span>
          <span className="brand-type"><strong>PODIUM</strong><b>PREDICT</b><small>RACE INTELLIGENCE</small></span>
        </button>
        <nav className="desktop-nav" aria-label="Primary navigation">
          {link("overview")}{link("calendar")}{link("results")}
          <div className="nav-menu-wrap" ref={standingsMenuRef}>
            <button type="button" className={`nav-link ${groupActive(standingsPages) ? "nav-active" : ""}`} onClick={() => setOpenMenu((menu) => menu === "standings" ? null : "standings")} aria-expanded={openMenu === "standings"}>Standings <ChevronDown size={14} /></button>
            {openMenu === "standings" ? <div className="nav-popover">{standingsPages.map((page) => link(page))}</div> : null}
          </div>
          <div className="nav-menu-wrap" ref={exploreMenuRef}>
            <button type="button" className={`nav-link ${groupActive(explorePages) ? "nav-active" : ""}`} onClick={() => setOpenMenu((menu) => menu === "explore" ? null : "explore")} aria-expanded={openMenu === "explore"}>Explore <ChevronDown size={14} /></button>
            {openMenu === "explore" ? <div className="nav-popover">{explorePages.map((page) => link(page))}</div> : null}
          </div>
          {link("analytics")}{link("what-if")}
        </nav>
        <div className="site-actions">
          <button className="theme-toggle" type="button" onClick={onToggleTheme} aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`} title={`Switch to ${theme === "light" ? "dark" : "light"} theme`}>{theme === "light" ? <Moon size={16} /> : <Sun size={16} />}</button>
          <span className="account-entry" title="Account features are planned, not available yet"><UserRound size={16} /> <span>Login</span><small>Coming soon</small></span>
          <button className="header-back" type="button" onClick={onGoBack}><ArrowLeft size={16} /> Back</button>
          <button className="mobile-menu" type="button" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu size={20} /></button>
        </div>
      </header>
      {mobileOpen ? <button className="nav-backdrop" aria-label="Close navigation" onClick={() => setMobileOpen(false)} /> : null}
      <aside className={`main-nav ${mobileOpen ? "main-nav-open" : ""}`} aria-label="Mobile navigation">
        <div className="mobile-nav-head"><span>Explore PodiumPredict</span><button className="mobile-close" type="button" onClick={() => setMobileOpen(false)} aria-label="Close navigation"><X size={20} /></button></div>
        <p>Race centre</p>{(["overview", "calendar", "results"] as PageId[]).map((page) => link(page, true))}
        <p>Championship</p>{standingsPages.map((page) => link(page, true))}
        <p>Discover</p>{mobileDiscoverPages.map((page) => link(page, true))}
        <button className="mobile-replay" type="button" onClick={() => { onReplayIntro(); setMobileOpen(false); }}>Replay cinematic intro</button>
      </aside>
      <main className="content-shell">
        <div className="section-crumb">Formula 1 data <span>/</span> {pages.find((page) => page.id === currentPage)?.label}</div>
        <div className="page-content">{children}</div>
      </main>
    </div>
  );
}
