import test from "node:test";
import assert from "node:assert/strict";
import {
  parseZoomVtt
} from "../providers/zoom-vtt.mjs";

const sample = `WEBVTT

1
00:00:17.240 --> 00:00:21.559
First caption

2
00:00:22.160 --> 00:00:24.119
Second caption
`;

test("Extracts precise millisecond timestamps", () => {
  const result = parseZoomVtt(sample);

  assert.equal(result.status, "ok");
  assert.equal(result.cues.length, 2);
  assert.equal(result.cues[0].startMs, 17240);
  assert.equal(result.cues[0].endMs, 21559);
  assert.equal(result.cues[0].timestamp, "00:00:17");
  assert.equal(
    result.metadata.numberedSequenceVerified,
    true
  );
});

test("Supports Hebrew, Arabic and English", () => {
  const result = parseZoomVtt(`WEBVTT

1
00:00:01.000 --> 00:00:02.000
שלום مرحبا Hello
`);

  assert.equal(result.status, "ok");
  assert.equal(result.cues[0].text, "שלום مرحبا Hello");
});

test("Supports BOM and Windows line endings", () => {
  const result = parseZoomVtt(
    "\uFEFF" + sample.replace(/\n/g, "\r\n")
  );

  assert.equal(result.status, "ok");
  assert.equal(result.cues.length, 2);
});

test("Rejects invalid headers", () => {
  assert.equal(
    parseZoomVtt("Invalid response").status,
    "invalid-vtt-header"
  );
});

test("Rejects missing numbered cues", () => {
  const result = parseZoomVtt(
    sample.replace("\n2\n", "\n3\n")
  );

  assert.equal(
    result.status,
    "vtt-cue-sequence-incomplete"
  );
});

test("Rejects backwards timestamps", () => {
  const result = parseZoomVtt(
    sample.replace(
      "00:00:22.160",
      "00:00:10.000"
    )
  );

  assert.equal(result.status, "invalid-vtt-chronology");
});

test("Rejects invalid caption duration", () => {
  const result = parseZoomVtt(
    sample.replace(
      "00:00:21.559",
      "00:00:10.000"
    )
  );

  assert.equal(result.status, "invalid-vtt-chronology");
});

test("Preserves captions sharing the same second", () => {
  const result = parseZoomVtt(`WEBVTT

1
00:00:01.100 --> 00:00:01.400
First

2
00:00:01.500 --> 00:00:01.900
Second
`);

  assert.equal(result.status, "ok");
  assert.equal(result.cues.length, 2);
  assert.equal(result.cues[0].timestamp, "00:00:01");
  assert.equal(result.cues[1].timestamp, "00:00:01");
  assert.notEqual(
    result.cues[0].startMs,
    result.cues[1].startMs
  );
});
