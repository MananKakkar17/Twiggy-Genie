import { useEffect } from "react";
import usePageTitle from "../../hooks/usePageTitle.js";
import ConnectSection from "./ConnectSection.jsx";
import HeroStage from "./HeroStage.jsx";
import HowSection from "./HowSection.jsx";
import PersonasSection from "./PersonasSection.jsx";
import PillNav from "./PillNav.jsx";
import SafetySection from "./SafetySection.jsx";
import SideDots from "./SideDots.jsx";
import TrackSection from "./TrackSection.jsx";

export default function LandingPage() {
  usePageTitle("");
  useEffect(() => {
    document.documentElement.classList.add("snap-y");
    return () => document.documentElement.classList.remove("snap-y");
  }, []);
  return (
    <div className="landing">
      <PillNav />
      <SideDots />
      <main>
        <HeroStage />
        <HowSection />
        <SafetySection />
        <TrackSection />
        <PersonasSection />
        <ConnectSection />
      </main>
    </div>
  );
}
