import DishArt from "../../components/DishArt.jsx";
import Logo, { LogoMark } from "../../components/Logo.jsx";
import Icon from "../../components/Icon.jsx";
import { ART_KINDS } from "../../lib/dishKind.js";

const SPECS = [
  ...ART_KINDS.filter((k) => !["dry", "rice", "curry"].includes(k)).map((kind) => ({ kind })),
  { kind: "dry", tone: "dark" },
  { kind: "dry", tone: "red", garnish: "paneer" },
  { kind: "dry", tone: "brown", garnish: "chicken" },
  ...["lemon", "cream", "schezwan", "fried", "khichdi", "upma"].map((tone) => ({ kind: "rice", tone })),
  { kind: "curry", tone: "dal" },
  { kind: "curry", tone: "butter", garnish: "paneer" },
  { kind: "curry", tone: "butter", garnish: "chicken" },
  { kind: "curry", tone: "kadai", garnish: "paneer" },
  { kind: "curry", tone: "rogan", garnish: "chicken" },
  { kind: "curry", tone: "coastal", garnish: "prawn" },
  { kind: "curry", tone: "coastal", garnish: "crab" },
  { kind: "curry", tone: "chettinad", garnish: "chicken" },
];

export default function ArtGallery() {
  return (
    <div style={{ padding: 24 }}>
      <div style={{ display: "flex", gap: 32, alignItems: "center", marginBottom: 24 }}>
        <Logo size={64} />
        <LogoMark size={28} />
        <LogoMark size={16} />
        {["genie", "browse", "orders", "shield", "activity", "plug", "user", "cart", "clock", "flame", "pin", "check", "x", "plus", "arrow", "send", "mic", "logout", "copy", "info", "alert", "lock", "refresh", "star", "search", "bolt", "tool", "bag", "history", "eye", "github"].map((n) => (
          <Icon key={n} name={n} size={22} />
        ))}
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill,minmax(150px,1fr))", gap: 14 }}>
        {SPECS.map((spec, i) => (
          <div key={i} style={{ background: "radial-gradient(circle at 50% 60%, var(--s3) 0%, var(--s2) 70%)", borderRadius: 18, padding: 14 }}>
            <DishArt kind={spec} size={120} />
            <div style={{ textAlign: "center", fontSize: 12, marginTop: 6 }}>
              {spec.kind} {spec.tone} {spec.garnish}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
