import test from "node:test";
import assert from "node:assert/strict";

import {
  detectImportantMoments
} from "../providers/important-moments.mjs";

function caption(text, timestamp = "00:01:00") {
  return { timestamp, text };
}

test("Detects Hebrew lecturer emphasis", () => {
  const result = detectImportantMoments([
    caption("שימו לב, זה חשוב")
  ]);

  assert.equal(result.length, 1);
  assert.equal(result[0].detectedPhrase, "lecturer emphasis");
});

test("Detects English examination cues", () => {
  const result = detectImportantMoments([
    caption("This will be on the exam")
  ]);

  assert.equal(result.length, 1);
  assert.equal(result[0].detectedPhrase, "exam cue");
});

test("Detects Arabic lecturer emphasis", () => {
  const result = detectImportantMoments([
    caption("انتبهوا، هذا مهم جداً")
  ]);

  assert.equal(result.length, 1);
  assert.equal(result[0].detectedPhrase, "lecturer emphasis");
});

test("Preserves original timestamp and text", () => {
  const original = caption(
    "This is important",
    "01:27:50"
  );

  const [result] = detectImportantMoments([original]);

  assert.equal(result.timestamp, original.timestamp);
  assert.equal(result.text, original.text);
});

test("Includes two context entries on each side", () => {
  const lines = [
    caption("First"),
    caption("Second"),
    caption("Important concept"),
    caption("Fourth"),
    caption("Fifth")
  ];

  const [result] = detectImportantMoments(lines);

  assert.deepEqual(result.context, lines);
});

test("Handles transcript boundaries safely", () => {
  const lines = [
    caption("Important introduction"),
    caption("Next caption"),
    caption("Final caption")
  ];

  const [result] = detectImportantMoments(lines);

  assert.deepEqual(result.context, lines);
});

test("Does not alter original transcript entries", () => {
  const lines = Object.freeze([
    Object.freeze(caption("Important")),
    Object.freeze(caption("Another caption"))
  ]);

  const before = JSON.stringify(lines);

  detectImportantMoments(lines);

  assert.equal(JSON.stringify(lines), before);
});

test("Returns no moments for an empty transcript", () => {
  assert.deepEqual(detectImportantMoments([]), []);
});

test("Returns no moments without matching phrases", () => {
  assert.deepEqual(
    detectImportantMoments([
      caption("Open the application")
    ]),
    []
  );
});

test("Preserves repeated emphasis captions", () => {
  const line = caption("This is important");

  assert.equal(
    detectImportantMoments([line, { ...line }]).length,
    2
  );
});
