export const PERSONAS = [
  {
    id: "default",
    label: "Default",
    short: "Veg, no peanut, ₹500",
    note: "Vegetarian, no peanuts, a ₹500 budget.",
    profile: { diet: "veg", allergens: ["peanut"], budget: 500 },
  },
  {
    id: "jain",
    label: "Jain, ₹500",
    short: "Jain, ₹500",
    note: "Jain diet. Only vegetarian dishes marked Jain-friendly are shown.",
    profile: { diet: "jain", allergens: [], budget: 500 },
  },
  {
    id: "peanut",
    label: "No peanut, ₹300",
    short: "No peanut, ₹300",
    note: "Eats everything except peanuts, on a tight ₹300 budget.",
    profile: { diet: "nonveg", allergens: ["peanut"], budget: 300 },
  },
  {
    id: "big",
    label: "Above ₹2,000",
    short: "Big order, ₹5,000",
    note: "A large budget, so orders above ₹2,000 need a second yes.",
    profile: { diet: "nonveg", allergens: [], budget: 5000 },
  },
];

export function personaById(id) {
  return PERSONAS.find((persona) => persona.id === id) || PERSONAS[0];
}

export function matchPersona(profile) {
  if (!profile) return null;
  const allergens = [...(profile.allergens || [])].sort().join(",");
  return (
    PERSONAS.find(
      (p) =>
        p.profile.diet === profile.diet &&
        p.profile.allergens.slice().sort().join(",") === allergens &&
        p.profile.budget === profile.budget,
    ) || null
  );
}

const DIET_WORDS = {
  veg: "Veg only",
  jain: "Jain",
  eggetarian: "Veg and egg",
  nonveg: "Non-veg ok",
};

export function dietLabel(diet) {
  return DIET_WORDS[diet] || diet;
}

export function allergenLabel(allergen) {
  return `No ${String(allergen).replace(/_/g, " ")}`;
}
