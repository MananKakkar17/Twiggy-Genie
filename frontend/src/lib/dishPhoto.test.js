import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { PHOTO_KEYS, photoKey } from "./dishPhoto.js";

const dishes = JSON.parse(readFileSync(resolve(process.cwd(), "../data/dishes.json"), "utf-8"));

describe("dishPhoto", () => {
  it("gives every dataset dish a photo key that has a file", () => {
    const keys = new Set(PHOTO_KEYS);
    dishes.forEach((dish) => {
      expect(keys.has(photoKey(dish.name, dish.cuisine))).toBe(true);
    });
  });

  it("has a file in public/food for every key", () => {
    PHOTO_KEYS.forEach((key) => {
      expect(() => readFileSync(resolve(process.cwd(), "public/food", `${key}.webp`))).not.toThrow();
    });
  });

  it("maps size suffixes and cuisines", () => {
    expect(photoKey("Mysore Masala Dosa (Combo)")).toBe("dosa");
    expect(photoKey("Mystery Dish", "Desserts")).toBe("jamun");
    expect(photoKey("Veg Thali (Coastal)")).toBe("thali");
  });
});
