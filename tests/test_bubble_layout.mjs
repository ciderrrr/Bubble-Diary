import assert from "node:assert/strict";
import test from "node:test";

import { boardHeight, diameterForContent, dropBubble, initialLayout, overlaps } from "../app/static/bubble-layout.mjs";

const example = [
  { id: "moved", x: 80, y: 94, radius: 25 },
  { id: "resident", x: 252, y: 94, radius: 25 },
  { id: "neighbor", x: 410, y: 94, radius: 30 }
];

function assertSeparated(layout, width) {
  for (const [index, circle] of layout.entries()) {
    assert.ok(circle.x - circle.radius >= 0 && circle.x + circle.radius <= width);
    assert.ok(circle.y - circle.radius >= 0);
    for (const other of layout.slice(index + 1)) {
      assert.equal(overlaps(circle, other), false, circle.id + " overlaps " + other.id);
    }
  }
}

test("longer full entries produce larger bubbles within the available width", () => {
  for (const width of [332, 1100]) {
    const small = diameterForContent(14, width);
    const medium = diameterForContent(90, width);
    const large = diameterForContent(500, width);
    assert.ok(small < medium && medium < large);
    assert.ok(large < width / 2);
  }
});

test("a drop at a free point keeps the exact center", () => {
  const next = dropBubble(example, "moved", { x: 163.5, y: 204.25 }, 500, 470);
  assert.deepEqual(next[0], { ...example[0], x: 163.5, y: 204.25 });
  assert.equal(next[1], example[1]);
  assert.equal(next[2], example[2]);
});

test("an occupied point takes the moved bubble and pushes its resident aside", () => {
  const next = dropBubble(example, "moved", example[1], 500, 470, 0);
  assert.equal(next[0].x, example[1].x);
  assert.equal(next[0].y, example[1].y);
  assert.ok(next[1].x > example[1].x);
  assert.equal(next[2], example[2]);
  assertSeparated(next, 500);
});

test("displacement near the board edge finds space inside the board", () => {
  const tight = [
    { id: "moved", x: 70, y: 208, radius: 36 },
    { id: "resident", x: 463, y: 110, radius: 23 },
    { id: "neighbor", x: 408, y: 110, radius: 20 },
    { id: "lower", x: 455, y: 170, radius: 22 }
  ];
  const next = dropBubble(tight, "moved", { x: 520, y: 112 }, 500, 330);
  assert.equal(next[0].x, 450);
  assert.equal(next[0].y, 112);
  assert.notDeepEqual(next[1], tight[1]);
  assertSeparated(next, 500);
});

test("normalized positions restore after reload and adapt to a narrow screen", () => {
  const items = Array.from({ length: 12 }, (_, index) => ({ id: String(index), length: 15 + index * 29 }));
  const width = 1080;
  const original = initialLayout(items, width);
  const next = dropBubble(original, "0", original[1], width, boardHeight(original), 0);
  const saved = Object.fromEntries(next.map(({ id, x, y }) => [id, [x / width, y / width]]));
  const restored = initialLayout(items, width, saved);
  for (const [index, circle] of restored.entries()) {
    assert.ok(Math.abs(circle.x - next[index].x) < 0.01);
    assert.ok(Math.abs(circle.y - next[index].y) < 0.01);
  }

  assertSeparated(initialLayout(items, 330, saved), 330);
});
