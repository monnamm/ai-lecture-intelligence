export function verifyRecordingDocument(
  expectedUrl,
  actualUrl = globalThis.location?.href
) {
  try {
    const expected = new URL(expectedUrl);
    const actual = new URL(actualUrl);

    return (
      expected.protocol === "https:" &&
      !expected.username &&
      !expected.password &&
      !expected.port &&
      actual.href === expected.href
    );

  } catch {
    return false;
  }
}

function verifiedResult(results, expectedDocumentId) {
  if (!Array.isArray(results) || results.length !== 1) {
    throw new Error("Recording document not verified.");
  }

  const result = results[0];

  if (
    result.frameId !== 0 ||
    typeof result.documentId !== "string" ||
    !result.documentId
  ) {
    throw new Error("Recording document not verified.");
  }

  if (
    expectedDocumentId &&
    result.documentId !== expectedDocumentId
  ) {
    throw new Error("Recording document changed.");
  }

  return result;
}

export async function createRecordingRunner(
  scripting,
  tabId,
  expectedUrl
) {
  const initialResults = await scripting.executeScript({
    target: {
      tabId,
      frameIds: [0]
    },
    func: verifyRecordingDocument,
    args: [expectedUrl]
  });

  const initial = verifiedResult(initialResults);

  if (initial.result !== true) {
    throw new Error("Recording URL changed.");
  }

  const documentId = initial.documentId;

  const target = {
    tabId,
    documentIds: [documentId]
  };

  async function verify() {
    const results = await scripting.executeScript({
      target,
      func: verifyRecordingDocument,
      args: [expectedUrl]
    });

    const result = verifiedResult(results, documentId);

    if (result.result !== true) {
      throw new Error("Recording URL changed.");
    }
  }

  return async function runExtractor(extractor) {
    await verify();

    const results = await scripting.executeScript({
      target,
      func: extractor
    });

    verifiedResult(results, documentId);

    await verify();

    return results;
  };
}
