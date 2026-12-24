const RULES = [
  [/dosa/, { kind: "dosa" }],
  [/idli/, { kind: "idli" }],
  [/medu vada/, { kind: "vada" }],
  [/vada pav|dabeli/, { kind: "pav" }],
  [/pav bhaji/, { kind: "pavbhaji" }],
  [/pani puri/, { kind: "puri" }],
  [/bhel|sprouts chaat|chaat/, { kind: "chaat" }],
  [/chole bhature|bhatura/, { kind: "bhatura" }],
  [/paratha/, { kind: "paratha" }],
  [/kathi roll|roll/, { kind: "roll" }],
  [/thali/, { kind: "thali" }],
  [/biryani/, { kind: "biryani" }],
  [/noodles|hakka/, { kind: "noodles" }],
  [/manchurian/, { kind: "dry", tone: "dark" }],
  [/chilli paneer/, { kind: "dry", tone: "red", garnish: "paneer" }],
  [/kung pao/, { kind: "dry", tone: "brown", garnish: "chicken" }],
  [/lemon rice/, { kind: "rice", tone: "lemon" }],
  [/jeera rice/, { kind: "rice", tone: "cream" }],
  [/schezwan/, { kind: "rice", tone: "schezwan" }],
  [/fried rice/, { kind: "rice", tone: "fried" }],
  [/khichdi/, { kind: "rice", tone: "khichdi" }],
  [/upma/, { kind: "rice", tone: "upma" }],
  [/dal makhani/, { kind: "curry", tone: "dal" }],
  [/butter chicken/, { kind: "curry", tone: "butter", garnish: "chicken" }],
  [/kadai paneer/, { kind: "curry", tone: "kadai", garnish: "paneer" }],
  [/paneer butter|butter masala/, { kind: "curry", tone: "butter", garnish: "paneer" }],
  [/rogan josh/, { kind: "curry", tone: "rogan", garnish: "chicken" }],
  [/crab/, { kind: "curry", tone: "coastal", garnish: "crab" }],
  [/prawn/, { kind: "curry", tone: "coastal", garnish: "prawn" }],
  [/chettinad/, { kind: "curry", tone: "chettinad", garnish: "chicken" }],
  [/fish fry|fish/, { kind: "fish" }],
  [/salad|quinoa|bowl/, { kind: "bowl" }],
  [/gulab jamun|jamun/, { kind: "jamun" }],
  [/rasmalai/, { kind: "rasmalai" }],
  [/brownie/, { kind: "brownie" }],
  [/custard/, { kind: "custard" }],
  [/chikki/, { kind: "chikki" }],
];

const BY_CUISINE = {
  "south indian": { kind: "dosa" },
  chinese: { kind: "noodles" },
  "street food": { kind: "chaat" },
  healthy: { kind: "bowl" },
  "north indian": { kind: "curry", tone: "butter", garnish: "leaf" },
  seafood: { kind: "fish" },
  biryani: { kind: "biryani" },
  desserts: { kind: "jamun" },
};

export function baseName(name) {
  let text = String(name || "").trim();
  for (;;) {
    const shorter = text.replace(/\s*\([^)]*\)\s*$/, "");
    if (shorter === text) return text;
    text = shorter;
  }
}

export function dishKind(name, cuisine = "") {
  const key = baseName(name).toLowerCase();
  for (const [pattern, spec] of RULES) {
    if (pattern.test(key)) return { tone: "", garnish: "", ...spec };
  }
  const fallback = BY_CUISINE[String(cuisine).toLowerCase()] || { kind: "bowl" };
  return { tone: "", garnish: "", ...fallback };
}

export const ART_KINDS = [
  "dosa", "idli", "vada", "pav", "pavbhaji", "puri", "chaat", "bhatura", "paratha", "roll", "thali",
  "biryani", "noodles", "dry", "rice", "curry", "fish", "bowl", "jamun", "rasmalai", "brownie", "custard", "chikki",
];
