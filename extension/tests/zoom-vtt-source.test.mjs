import test from "node:test";
import assert from "node:assert/strict";

import {
  collectZoomVttResource
} from "../providers/zoom-vtt-source.mjs";

const page =
  "https://university.zoom.us/rec/play/example";

const resource =
  "https://university.zoom.us/rec/vtt" +
  "?type=transcript&fid=synthetic-private";

const vtt = `WEBVTT

1
00:00:01.000 --> 00:00:02.000
Example caption
`;

function fixture({
  resources = [resource],
  currentPage = page,
  visible = true,
  navigation = page,
  responseBody = vtt,
  status = 200
} = {}) {
  const calls = [];

  const doc = {
    title: "Synthetic Zoom Lecture",
    querySelectorAll() {
      return [{
        getClientRects() {
          return visible ? [{}] : [];
        }
      }];
    }
  };

  const perf = {
    getEntriesByType(type) {
      if (type === "navigation") {
        return [{ name: navigation }];
      }

      return resources.map(name => ({
        name,
        initiatorType: "xmlhttprequest"
      }));
    }
  };

  const fetcher = async (url, options) => {
    calls.push({ url, options });
    return new Response(responseBody, { status });
  };

  return {
    calls,
    run: () => collectZoomVttResource(
      doc,
      { href: currentPage },
      perf,
      fetcher
    )
  };
}

test("Retrieves an observed transcript using GET", async () => {
  const { run, calls } = fixture();
  const result = await run();

  assert.equal(result.status, "ok");
  assert.equal(result.vtt, vtt);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].options.method, "GET");
  assert.equal(calls[0].options.mode, "same-origin");
  assert.equal(
    calls[0].options.credentials,
    "same-origin"
  );
  assert.equal(calls[0].options.redirect, "error");
  assert.equal(
    JSON.stringify(result).includes("synthetic-private"),
    false
  );
});

test("Rejects cross-origin transcript resources", async () => {
  const { run, calls } = fixture({
    resources: [
      "https://other.example/vtt?type=transcript"
    ]
  });

  assert.equal(
    (await run()).status,
    "vtt-resource-not-found"
  );

  assert.equal(calls.length, 0);
});

test("Rejects ambiguous resources", async () => {
  const { run, calls } = fixture({
    resources: [resource, resource + "&other=1"]
  });

  assert.equal(
    (await run()).status,
    "vtt-resource-ambiguous"
  );

  assert.equal(calls.length, 0);
});

test("Requires an open transcript panel", async () => {
  const { run, calls } = fixture({ visible: false });

  assert.equal(
    (await run()).status,
    "transcript-not-open"
  );

  assert.equal(calls.length, 0);
});

test("Rejects an unverified navigation", async () => {
  const { run, calls } = fixture({
    navigation:
      "https://university.zoom.us/rec/play/other"
  });

  assert.equal(
    (await run()).status,
    "vtt-navigation-unverified"
  );

  assert.equal(calls.length, 0);
});

test("Does not retry denied requests", async () => {
  const { run, calls } = fixture({ status: 403 });

  assert.equal(
    (await run()).status,
    "vtt-resource-unavailable"
  );

  assert.equal(calls.length, 1);
});

test("Rejects responses that are not WebVTT", async () => {
  const { run } = fixture({
    responseBody: "<html>Login required</html>"
  });

  assert.equal(
    (await run()).status,
    "vtt-invalid-response"
  );
});

test("Does not invent a missing resource URL", async () => {
  const { run, calls } = fixture({ resources: [] });

  assert.equal(
    (await run()).status,
    "vtt-resource-not-found"
  );

  assert.equal(calls.length, 0);
});


test("Rejects changed recording query parameters", async () => {
  const { run, calls } = fixture({
    navigation: page + "?id=original",
    currentPage: page + "?id=changed"
  });

  assert.equal(
    (await run()).status,
    "vtt-navigation-unverified"
  );

  assert.equal(calls.length, 0);
});

test("Accepts matching recording query parameters", async () => {
  const url = page + "?id=synthetic";

  const { run, calls } = fixture({
    navigation: url,
    currentPage: url
  });

  assert.equal(
    (await run()).status,
    "ok"
  );

  assert.equal(calls.length, 1);
});

test("Rejects non-standard recording ports directly", async () => {
  const { run, calls } = fixture({
    currentPage:
      "https://university.zoom.us:8443/rec/play/example"
  });

  assert.equal(
    (await run()).status,
    "unsupported-page"
  );

  assert.equal(calls.length, 0);
});
