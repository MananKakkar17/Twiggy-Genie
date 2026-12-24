import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { ART_KINDS, baseName, dishKind } from "./dishKind.js";

const dishes = JSON.parse(readFileSync(resolve(process.cwd(), "../data/dishes.json"), "utf8"));
const restaurants = JSON.parse(readFileSync(resolve(process.cwd(), "../data/restaurants.json"), "utf8"));
const cuisineOf = Object.fromEntries(restaurants.map((r) => [r.id, r.cuisine]));

const EXPECTED = {
  "Masala Dosa": "dosa",
  "Mysore Masala Dosa": "dosa",
  "Idli Sambar": "idli",
  "Medu Vada": "vada",
  "Vada Pav": "pav",
  Dabeli: "pav",
  "Pav Bhaji": "pavbhaji",
  "Pani Puri": "puri",
  "Bhel Puri": "chaat",
  "Sprouts Chaat": "chaat",
  "Chole Bhature": "bhatura",
  "Aloo Paratha": "paratha",
  "Chicken Kathi Roll": "roll",
  "Veg Thali": "thali",
  "Mutton Biryani": "biryani",
  "Egg Biryani": "biryani",
  "Paneer Biryani": "biryani",
  "Veg Dum Biryani": "biryani",
  "Hyderabadi Chicken Biryani": "biryani",
  "Veg Hakka Noodles": "noodles",
  "Veg Manchurian": "dry",
  "Chilli Paneer": "dry",
  "Kung Pao Chicken": "dry",
  "Lemon Rice": "rice",
  "Jeera Rice": "rice",
  "Egg Fried Rice": "rice",
  "Schezwan Fried Rice": "rice",
  "Millet Khichdi": "rice",
  "Rava Upma": "rice",
  "Dal Makhani": "curry",
  "Butter Chicken": "curry",
  "Kadai Paneer": "curry",
  "Paneer Butter Masala": "curry",
  "Rogan Josh": "curry",
  "Crab Masala": "curry",
  "Prawn Curry": "curry",
  "Chettinad Chicken": "curry",
  "Fish Fry": "fish",
  "Quinoa Salad": "bowl",
  "Paneer Tikka Salad": "bowl",
  "Grilled Chicken Bowl": "bowl",
  "Gulab Jamun": "jamun",
  Rasmalai: "rasmalai",
  "Chocolate Brownie": "brownie",
  "Fruit Custard": "custard",
  "Peanut Chikki": "chikki",
};

describe("dishKind", () => {
  it("strips portion words in brackets", () => {
    expect(baseName("Crab Masala (Large)")).toBe("Crab Masala");
    expect(baseName("Veg Thali (Coastal) (Combo)")).toBe("Veg Thali");
    expect(baseName("Idli Sambar")).toBe("Idli Sambar");
  });

  it("draws every one of the dataset's dish names with the right picture, without cuisine help", () => {
    const bases = new Set(dishes.map((d) => baseName(d.name)));
    expect([...bases].sort()).toEqual(Object.keys(EXPECTED).sort());
    for (const [name, kind] of Object.entries(EXPECTED)) expect(dishKind(name).kind, name).toBe(kind);
  });

  it("gives every dish in the dataset a picture that exists, portions and all", () => {
    for (const dish of dishes) {
      const spec = dishKind(dish.name, cuisineOf[dish.restaurant_id]);
      expect(ART_KINDS, dish.name).toContain(spec.kind);
    }
  });

  it("falls back on the cuisine, then on a bowl, for names it has never seen", () => {
    expect(dishKind("Mystery Special", "Desserts").kind).toBe("jamun");
    expect(dishKind("Mystery Special", "Seafood").kind).toBe("fish");
    expect(dishKind("Mystery Special", "").kind).toBe("bowl");
    expect(dishKind(undefined).kind).toBe("bowl");
  });

  it("tells curries apart by tone and garnish", () => {
    expect(dishKind("Prawn Curry (Special)")).toMatchObject({ kind: "curry", garnish: "prawn" });
    expect(dishKind("Crab Masala")).toMatchObject({ garnish: "crab" });
    expect(dishKind("Dal Makhani").tone).toBe("dal");
  });
});
