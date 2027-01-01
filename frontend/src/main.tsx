import { Component, lazy, StrictMode, Suspense, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { useIntro } from "./hooks/useIntro";
import { useAppNavigation } from "./hooks/useAppNavigation";
import { useTheme } from "./hooks/useTheme";
import { AppShell } from "./layouts/AppShell";
import { PageRouter } from "./pages/PageRouter";
import "./styles/index.css";
import "./styles/motorsport.css";

const IntroScreen = lazy(() => import("./components/IntroScreen").then(m => ({ default: m.IntroScreen })));

class PageErrorBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (!this.state.failed) return this.props.children;
    return <main className="pp-wrap route-error" role="alert">
      <h1>Page unavailable</h1>
      <p>The page or its data could not load.</p>
      <button onClick={() => window.location.reload()}>Reload page</button>
      <a href="./">Return home</a>
    </main>;
  }
}

function App() {
  const { route, page, navigateRoute, goBack } = useAppNavigation();
  const { showIntro, dismissIntro, replayIntro } = useIntro();
  const { theme, toggleTheme } = useTheme();

  if (showIntro) return <Suspense fallback={<p role="status">Loading intro…</p>}><IntroScreen onEnter={dismissIntro} /></Suspense>;

  return (
    <AppShell currentPage={page} onGoBack={goBack} onReplayIntro={replayIntro} theme={theme} onToggleTheme={toggleTheme}>
      <PageRouter route={route} onNavigateRoute={navigateRoute} />
    </AppShell>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode><PageErrorBoundary><App /></PageErrorBoundary></StrictMode>,
);
