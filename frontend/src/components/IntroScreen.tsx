import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, Gauge, SkipForward } from "lucide-react";
import { useState } from "react";

type IntroScreenProps = { onEnter: () => void };

export function IntroScreen({ onEnter }: IntroScreenProps) {
  const reduceMotion = useReducedMotion();
  const [launching, setLaunching] = useState(false);

  const enter = () => {
    if (launching) return;
    if (reduceMotion) {
      onEnter();
      return;
    }
    setLaunching(true);
    window.setTimeout(onEnter, 720);
  };

  return (
    <main className="intro-shell" aria-label="PodiumPredict introduction">
      <div className="intro-noise" aria-hidden="true" />
      <div className="intro-grid" aria-hidden="true" />
      <motion.div
        className="intro-copy"
        animate={launching ? { opacity: 0, y: -24 } : { opacity: 1, y: 0 }}
        transition={{ duration: 0.28 }}
      >
        <p className="eyebrow"><Gauge size={14} /> Performance intelligence</p>
        <h1>PODIUM<span>PREDICT</span></h1>
        <p className="intro-tagline">Predict the Race. Understand the Strategy. Own the Podium.</p>
      </motion.div>

      <motion.button
        className="car-trigger"
        type="button"
        onClick={enter}
        aria-label="Enter PodiumPredict"
        animate={launching ? { x: "125vw", scale: 1.12, opacity: 0, filter: "blur(9px)" } : { x: 0, scale: 1, opacity: 1 }}
        transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
      >
        <img
          src="/images/rb19-inspired-concept.png"
          alt="Illustrative, unbranded RB19-inspired Formula 1 concept car"
        />
        <span className="car-label">Illustrative RB19-inspired visual · replaceable asset</span>
      </motion.button>

      <motion.div
        className="intro-action"
        animate={launching ? { opacity: 0, y: 16 } : { opacity: 1, y: 0 }}
      >
        <button className="enter-button" type="button" onClick={enter}>
          <span>Touch the car to enter</span><ArrowRight size={18} />
        </button>
        <button className="skip-button" type="button" onClick={onEnter}>
          <SkipForward size={15} /> Skip intro
        </button>
      </motion.div>

      <p className="intro-corner">01 / DATA-DRIVEN RACE INTELLIGENCE</p>
    </main>
  );
}
