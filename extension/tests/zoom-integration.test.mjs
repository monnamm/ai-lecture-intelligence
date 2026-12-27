import test from "node:test";
import assert from "node:assert/strict";

import {
  extractZoomTranscript
} from "../providers/zoom.mjs";

const url =
  "https://university.zoom.us/rec/play/example";

function fixture() {
  return {
    status: "ok",
    layout: "virtual",
    coverage: "rendered-index-range-verified",
    url: "https://university.zoom.us",
    title: "Synthetic Zoom Lecture",
    captionCount: 3,

    rows: [
      {
        index: 0,
        text: "First caption",
        timestamp: "00:00:02"
      },
      {
        index: 1,
        text: "Second caption",
        timestamp: null
      },
      {
        index: 2,
        text: "Third caption",
        timestamp: "00:00:10"
      }
    ]
  };
}

test("Converts virtual rows into timestamp groups", () => {
  const result = extractZoomTranscript(
    null, url, fixture()
  );

  assert.equal(result.status, "ok");
  assert.equal(result.metadata.layout, "virtual");
  assert.equal(result.metadata.captionCount, 3);
  assert.equal(result.transcript.length, 2);

  assert.equal(
    result.transcript[0].text,
    "First caption Second caption"
  );
});

test("Rejects missing virtual indices", () => {
  const data = fixture();
  data.rows[1].index = 9;

  assert.equal(
    extractZoomTranscript(null, url, data).status,
    "virtual-coverage-incomplete"
  );
});

test("Rejects mismatched caption counts", () => {
  const data = fixture();
  data.captionCount = 20;

  assert.equal(
    extractZoomTranscript(null, url, data).status,
    "virtual-coverage-incomplete"
  );
});

test("Rejects mismatched source origins", () => {
  const data = fixture();
  data.url = "https://another.zoom.us";

  assert.equal(
    extractZoomTranscript(null, url, data).status,
    "virtual-coverage-incomplete"
  );
});

test("Rejects malformed virtual timestamps", () => {
  const data = fixture();
  data.rows[0].timestamp = "00:99:99";

  assert.equal(
    extractZoomTranscript(null, url, data).status,
    "invalid-timestamp"
  );
});

test("Rejects unanchored virtual captions", () => {
  const data = fixture();
  data.rows[0].timestamp = null;

  assert.equal(
    extractZoomTranscript(null, url, data).status,
    "unanchored-caption"
  );
});
