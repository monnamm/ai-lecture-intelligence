import test from "node:test";
import assert from "node:assert/strict";
import {
  extractZoomTranscript
} from "../providers/zoom.mjs";

const zoomUrl =
  "https://university.zoom.us/rec/play/example";

function makeRow(text, timestamp = null) {
  return {
    querySelector(selector) {
      if (selector === ".timeline .text") {
        return { textContent: text };
      }

      if (
        selector === ".user-info-right .time" &&
        timestamp !== null
      ) {
        return { textContent: timestamp };
      }

      return null;
    }
  };
}

function makeDocument(rows, visible = true) {
  return {
    title: "Synthetic Zoom Lecture",

    querySelectorAll(selector) {
      if (selector !== "ul.transcript-list") {
        return [];
      }

      return [{
        getClientRects() {
          return visible ? [{}] : [];
        },

        querySelectorAll() {
          return rows;
        }
      }];
    }
  };
}

test("Extracts individually timestamped captions", () => {
  const result = extractZoomTranscript(
    makeDocument([
      makeRow("First caption", "00:00:02"),
      makeRow("Second caption", "00:00:05")
    ]),
    zoomUrl
  );

  assert.equal(result.status, "ok");
  assert.equal(result.transcript.length, 2);
  assert.equal(
    result.metadata.timestampPrecision,
    "caption-start"
  );
});

test("Groups untimestamped continuation captions", () => {
  const result = extractZoomTranscript(
    makeDocument([
      makeRow("First caption", "00:00:02"),
      makeRow("Second caption"),
      makeRow("Third caption"),
      makeRow("Fourth caption", "00:01:10")
    ]),
    zoomUrl
  );

  assert.equal(result.status, "ok");
  assert.equal(result.transcript.length, 2);
  assert.equal(result.metadata.captionCount, 4);
  assert.equal(result.metadata.timestampCount, 2);

  assert.equal(
    result.transcript[0].text,
    "First caption Second caption Third caption"
  );

  assert.equal(
    result.metadata.timestampPrecision,
    "group-start"
  );
});

test("Preserves repeated caption text", () => {
  const result = extractZoomTranscript(
    makeDocument([
      makeRow("Important", "00:00:02"),
      makeRow("Important")
    ]),
    zoomUrl
  );

  assert.equal(
    result.transcript[0].text,
    "Important Important"
  );
});

test("Preserves multilingual captions", () => {
  const result = extractZoomTranscript(
    makeDocument([
      makeRow("שלום", "00:00:02"),
      makeRow("مرحبا"),
      makeRow("Hello")
    ]),
    zoomUrl
  );

  assert.equal(
    result.transcript[0].text,
    "שלום مرحبا Hello"
  );
});

test("Rejects an unanchored first caption", () => {
  const result = extractZoomTranscript(
    makeDocument([makeRow("No timestamp")]),
    zoomUrl
  );

  assert.equal(result.status, "unanchored-caption");
  assert.equal(result.transcript.length, 0);
});

test("Rejects malformed timestamps", () => {
  const result = extractZoomTranscript(
    makeDocument([makeRow("Caption", "00:99:99")]),
    zoomUrl
  );

  assert.equal(result.status, "invalid-timestamp");
});

test("Rejects backwards timestamps", () => {
  const result = extractZoomTranscript(
    makeDocument([
      makeRow("First caption", "00:01:00"),
      makeRow("Second caption", "00:00:30")
    ]),
    zoomUrl
  );

  assert.equal(
    result.status,
    "non-monotonic-timestamps"
  );
});

test("Requires an open transcript panel", () => {
  const result = extractZoomTranscript(
    makeDocument([
      makeRow("Caption", "00:00:02")
    ], false),
    zoomUrl
  );

  assert.equal(result.status, "transcript-not-open");
});

test("Rejects an empty transcript", () => {
  const result = extractZoomTranscript(
    makeDocument([]),
    zoomUrl
  );

  assert.equal(result.status, "empty-transcript");
});

test("Rejects missing caption text", () => {
  const result = extractZoomTranscript(
    makeDocument([
      makeRow("", "00:00:02")
    ]),
    zoomUrl
  );

  assert.equal(result.status, "missing-caption");
});

test("Rejects non-Zoom websites", () => {
  const result = extractZoomTranscript(
    makeDocument([]),
    "https://zoom.us.example.com/rec/play/example"
  );

  assert.equal(result.status, "unsupported-page");
});

test("Does not expose private recording URLs", () => {
  const result = extractZoomTranscript(
    makeDocument([
      makeRow("Caption", "00:00:02")
    ]),
    zoomUrl + "?passcode=synthetic-secret"
  );

  assert.equal(result.url, "https://university.zoom.us");

  assert.equal(
    JSON.stringify(result).includes("synthetic-secret"),
    false
  );
});
