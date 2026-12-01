import { useCallback, useState } from "react";

const INTRO_STORAGE_KEY = "podiumpredict-intro-seen";

function hasSeenIntro() {
  try {
    return window.localStorage.getItem(INTRO_STORAGE_KEY) === "true";
  } catch {
    return false;
  }
}

export function useIntro() {
  const [showIntro, setShowIntro] = useState(() => !hasSeenIntro());

  const dismissIntro = useCallback(() => {
    try {
      window.localStorage.setItem(INTRO_STORAGE_KEY, "true");
    } catch {
      // A blocked storage API should never prevent entry to the application.
    }
    setShowIntro(false);
  }, []);

  const replayIntro = useCallback(() => setShowIntro(true), []);

  return { showIntro, dismissIntro, replayIntro };
}
