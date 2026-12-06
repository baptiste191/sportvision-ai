import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { filterLibrary } from "../src/sportvision_ai/web/assets/library.mjs";

const source = new URL("../src/sportvision_ai/training/exercise_catalog.json", import.meta.url);
const catalog = JSON.parse(readFileSync(source, "utf8"));

test("type, target muscle and equipment combine with accent-insensitive search", () => {
  const matches = filterLibrary(catalog, {
    search: "genou flechi",
    kind: "stretch",
    muscle: "Mollets",
    equipment: "Mur",
  });
  assert.deepEqual(matches.map(({ id }) => id), ["bent-knee-calf-stretch"]);
});

test("runner foot preparation includes several types and can be filtered by available equipment", () => {
  const matches = filterLibrary(catalog, { goal: "runner-foot", equipment: "Sans matériel" });
  assert.deepEqual(new Set(matches.map(({ kind }) => kind)), new Set([
    "strength", "balance", "mobility",
  ]));
  assert.ok(matches.some(({ id }) => id === "short-foot"));
});

test("video filter exposes only an implemented analyzer", () => {
  assert.deepEqual(filterLibrary(catalog, { video: true }).map(({ id }) => id), ["bodyweight-squat"]);
});

test("primary target mode excludes movements that train the muscle secondarily", () => {
  const filters = { search: "Pompes", muscle: "Triceps" };
  assert.ok(filterLibrary(catalog, filters).some(({ id }) => id === "push-up"));
  assert.equal(filterLibrary(catalog, { ...filters, primary: true }).length, 0);
});
