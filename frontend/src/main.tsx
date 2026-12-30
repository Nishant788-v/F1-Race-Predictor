import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { IntroScreen } from "./components/IntroScreen";
import { useIntro } from "./hooks/useIntro";
import { useAppNavigation } from "./hooks/useAppNavigation";
import { useTheme } from "./hooks/useTheme";
import { AppShell } from "./layouts/AppShell";
import { PageRouter } from "./pages/PageRouter";
import "./styles/index.css";
import "./styles/motorsport.css";

function App() {
  const { route, page, navigateRoute, goBack } = useAppNavigation();
  const { showIntro, dismissIntro, replayIntro } = useIntro();
  const { theme, toggleTheme } = useTheme();

  if (showIntro) return <IntroScreen onEnter={dismissIntro} />;

  return (
    <AppShell currentPage={page} onGoBack={goBack} onReplayIntro={replayIntro} theme={theme} onToggleTheme={toggleTheme}>
      <PageRouter route={route} onNavigateRoute={navigateRoute} />
    </AppShell>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode><App /></StrictMode>,
);
