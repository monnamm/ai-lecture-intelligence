import { detectPlatform } from "./detector.mjs";

export function verifyPublicSourceOrigin(
  sourceUrl,
  expectedUrl
) {
  try {
    const expectedPlatform = detectPlatform(expectedUrl);

    if (
      expectedPlatform !== "legacy" &&
      expectedPlatform !== "zoom-recording"
    ) {
      return null;
    }

    if (detectPlatform(sourceUrl) === "unsupported") {
      return null;
    }

    const expected = new URL(expectedUrl);
    const source = new URL(sourceUrl);

    if (source.origin !== expected.origin) {
      return null;
    }

    return source.origin;

  } catch {
    return null;
  }
}
