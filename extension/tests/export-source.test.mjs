import test from "node:test";
import assert from "node:assert/strict";

import {
  verifyPublicSourceOrigin
} from "../providers/export-source.mjs";

const zoom =
  "https://university.zoom.us/rec/play/example";

const panopto =
  "https://huji.cloud.panopto.eu/Panopto/Pages/Viewer.aspx";

test("Removes private Zoom recording parameters", () => {
  const url = zoom + "?token=synthetic-secret#private";

  assert.equal(
    verifyPublicSourceOrigin(url, url),
    "https://university.zoom.us"
  );
});

test("Removes private Panopto recording parameters", () => {
  const url = panopto + "?id=synthetic-secret#private";

  assert.equal(
    verifyPublicSourceOrigin(url, url),
    "https://huji.cloud.panopto.eu"
  );
});

test("Accepts an already sanitised Zoom origin", () => {
  assert.equal(
    verifyPublicSourceOrigin(
      "https://university.zoom.us",
      zoom
    ),
    "https://university.zoom.us"
  );
});

test("Rejects mismatched source origins", () => {
  assert.equal(
    verifyPublicSourceOrigin(panopto, zoom),
    null
  );
});

test("Rejects embedded source credentials", () => {
  assert.equal(
    verifyPublicSourceOrigin(
      "https://user:password@university.zoom.us",
      zoom
    ),
    null
  );
});

test("Rejects unsupported extraction platforms", () => {
  assert.equal(
    verifyPublicSourceOrigin(
      "https://example.com",
      "https://example.com"
    ),
    null
  );
});

test("Rejects deceptive source domains", () => {
  assert.equal(
    verifyPublicSourceOrigin(
      "https://university.zoom.us.example.com",
      zoom
    ),
    null
  );
});

test("Rejects invalid source values", () => {
  assert.equal(
    verifyPublicSourceOrigin(null, zoom),
    null
  );
});

test("Rejects non-standard source ports", () => {
  assert.equal(
    verifyPublicSourceOrigin(
      "https://university.zoom.us:8443",
      zoom
    ),
    null
  );
});
