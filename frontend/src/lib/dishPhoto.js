import { baseName } from "./dishKind.js";

const RULES = [
  [/dosa/, "dosa"],
  [/idli/, "idli"],
  [/medu vada/, "vada"],
  [/vada pav|dabeli/, "vadapav"],
  [/pav bhaji/, "pavbhaji"],
  [/pani puri/, "puri"],
  [/bhel|chaat/, "chaat"],
  [/chole bhature|bhatura/, "bhatura"],
  [/paratha/, "paratha"],
  [/roll/, "roll"],
  [/thali/, "thali"],
  [/biryani/, "biryani"],
  [/noodles|hakka/, "noodles"],
  [/manchurian/, "manchurian"],
  [/chilli paneer/, "chillipaneer"],
  [/kung pao/, "kungpao"],
  [/lemon rice/, "lemonrice"],
  [/jeera rice/, "jeerarice"],
  [/fried rice|schezwan/, "friedrice"],
  [/khichdi/, "khichdi"],
  [/upma/, "upma"],
  [/dal makhani/, "dal"],
  [/butter chicken/, "butterchicken"],
  [/kadai paneer|paneer butter|butter masala/, "paneercurry"],
  [/rogan josh/, "rogan"],
  [/chettinad/, "chettinad"],
  [/crab|prawn/, "seafood"],
  [/fish/, "fish"],
  [/salad|quinoa|bowl/, "salad"],
  [/gulab jamun|jamun/, "jamun"],
  [/rasmalai/, "rasmalai"],
  [/brownie/, "brownie"],
  [/custard/, "custard"],
  [/chikki/, "chikki"],
];

const BY_CUISINE = {
  "south indian": "dosa",
  chinese: "noodles",
  "street food": "chaat",
  healthy: "salad",
  "north indian": "paneercurry",
  seafood: "seafood",
  biryani: "biryani",
  desserts: "jamun",
};

export const PHOTO_KEYS = [
  "dosa", "idli", "vada", "vadapav", "pavbhaji", "puri", "chaat", "bhatura", "paratha", "roll", "thali", "biryani",
  "noodles", "manchurian", "chillipaneer", "kungpao", "lemonrice", "jeerarice", "friedrice", "khichdi", "upma", "dal",
  "butterchicken", "paneercurry", "rogan", "chettinad", "seafood", "fish", "salad", "jamun", "rasmalai", "brownie",
  "custard", "chikki",
];

export function photoKey(name, cuisine = "") {
  const key = baseName(name).toLowerCase();
  for (const [pattern, photo] of RULES) {
    if (pattern.test(key)) return photo;
  }
  return BY_CUISINE[String(cuisine).toLowerCase()] || "thali";
}

export function photoSrc(name, cuisine = "") {
  return `/food/${photoKey(name, cuisine)}.webp`;
}
