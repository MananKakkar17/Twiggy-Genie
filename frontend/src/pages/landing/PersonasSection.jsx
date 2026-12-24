import PersonaCards from "../../components/PersonaCards.jsx";
import Reveal from "./Reveal.jsx";

export default function PersonasSection() {
  return (
    <section className="ls ls-personas" id="personas" aria-labelledby="personas-title">
      <div className="ls-inner block-inner">
        <Reveal as="h2" className="ls-title">
          <span id="personas-title">
            Try the rules <i className="serif">as someone else</i>
          </span>
        </Reveal>
        <Reveal as="p" className="muted block-lede" delay={0.12}>
          Pick a persona to open the app with that diet, allergens and budget. No sign-up. Ask for something it can't have and watch it say no.
        </Reveal>
        <Reveal delay={0.24} y={40}>
          <PersonaCards />
        </Reveal>
      </div>
    </section>
  );
}
