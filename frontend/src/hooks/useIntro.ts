import { useState } from "react";

export function useIntro() {
  const [showIntro, setShowIntro] = useState(false);
  return {
    showIntro,
    dismissIntro: () => setShowIntro(false),
    replayIntro: () => setShowIntro(true),
  };
}
