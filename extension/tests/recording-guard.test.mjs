import test from "node:test";
import assert from "node:assert/strict";

import {
  verifyRecordingDocument,
  createRecordingRunner
} from "../providers/recording-guard.mjs";

const url =
  "https://university.zoom.us/rec/play/example";

test("Accepts matching recording identity", () => {
  assert.equal(
    verifyRecordingDocument(url, url),
    true
  );
});

test("Rejects changed recording pathname", () => {
  assert.equal(
    verifyRecordingDocument(url, url + "-other"),
    false
  );
});

test("Rejects changed recording query", () => {
  assert.equal(
    verifyRecordingDocument(
      url + "?id=1",
      url + "?id=2"
    ),
    false
  );
});

test("Rejects changed recording origin", () => {
  assert.equal(
    verifyRecordingDocument(
      url,
      "https://example.com/rec/play/example"
    ),
    false
  );
});

test("Rejects insecure recording identity", () => {
  const insecure = url.replace("https:", "http:");

  assert.equal(
    verifyRecordingDocument(insecure, insecure),
    false
  );
});

function fixture() {
  const calls = [];
  const state = {
    href: url,
    documentId: "original-document"
  };

  const scripting = {
    async executeScript(options) {
      calls.push(options);

      const result =
        options.func === verifyRecordingDocument
          ? verifyRecordingDocument(
              options.args[0],
              state.href
            )
          : await options.func();

      return [{
        frameId: 0,
        documentId: state.documentId,
        result
      }];
    }
  };

  return { calls, state, scripting };
}

test("Binds extraction to original document", async () => {
  const { calls, scripting } = fixture();

  const run = await createRecordingRunner(
    scripting, 1, url
  );

  const result = await run(() => "captions");

  assert.equal(result[0].result, "captions");

  assert.deepEqual(calls[0].target.frameIds, [0]);

  for (const call of calls.slice(1)) {
    assert.deepEqual(
      call.target.documentIds,
      ["original-document"]
    );
  }
});

test("Rejects navigation before document binding", async () => {
  const { state, scripting } = fixture();

  state.href = url + "-other";

  await assert.rejects(
    createRecordingRunner(scripting, 1, url)
  );
});

test("Rejects navigation before extraction", async () => {
  const { state, scripting } = fixture();

  const run = await createRecordingRunner(
    scripting, 1, url
  );

  state.href = url + "-other";

  let extracted = false;

  await assert.rejects(run(() => {
    extracted = true;
  }));

  assert.equal(extracted, false);
});

test("Rejects navigation during extraction", async () => {
  const { state, scripting } = fixture();

  const run = await createRecordingRunner(
    scripting, 1, url
  );

  await assert.rejects(run(() => {
    state.href = url + "-other";
    return "unverified captions";
  }));
});

test("Rejects replacement document", async () => {
  const { state, scripting } = fixture();

  const run = await createRecordingRunner(
    scripting, 1, url
  );

  state.documentId = "replacement-document";

  await assert.rejects(run(() => "captions"));
});
