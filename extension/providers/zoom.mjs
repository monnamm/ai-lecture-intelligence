export function extractZoomTranscript(
  doc = document,
  rawUrl = location.href,
  collected = null
) {
  function fail(status) {
    return {
      status,
      transcript: [],
      importantMoments: []
    };
  }

  function parseTimestamp(value) {
    if (!/^(?:\d{1,3}:)?\d{1,2}:[0-5]\d$/.test(value)) {
      return null;
    }

    const parts = value.split(":").map(Number);

    if (parts.length === 3 && parts[1] >= 60) {
      return null;
    }

    const seconds = parts.reduce(
      (total, part) => total * 60 + part,
      0
    );

    const timestamp = [
      Math.floor(seconds / 3600),
      Math.floor((seconds % 3600) / 60),
      seconds % 60
    ].map(part => String(part).padStart(2, "0"))
      .join(":");

    return { seconds, timestamp };
  }

  let url;

  try {
    url = new URL(rawUrl);
  } catch {
    return fail("unsupported-page");
  }

  const isZoom =
    url.hostname === "zoom.us" ||
    url.hostname.endsWith(".zoom.us");

  if (
    !isZoom ||
    url.protocol !== "https:" ||
    url.username ||
    url.password ||
    !/^\/rec\/(?:play|share)\/[^/]+/.test(url.pathname)
  ) {
    return fail("unsupported-page");
  }

  let rows;

  if (collected !== null) {
    if (
      collected.status !== "ok" ||
      collected.layout !== "virtual" ||
      collected.coverage !== "rendered-index-range-verified" ||
      collected.url !== url.origin ||
      !Array.isArray(collected.rows) ||
      collected.rows.length === 0 ||
      collected.captionCount !== collected.rows.length ||
      collected.rows.some((row, index) =>
        !row ||
        row.index !== index ||
        typeof row.text !== "string" ||
        (
          row.timestamp !== null &&
          typeof row.timestamp !== "string"
        )
      )
    ) {
      return fail("virtual-coverage-incomplete");
    }

    rows = collected.rows;

  } else {
    const lists = [
      ...doc.querySelectorAll("ul.transcript-list")
    ];

    if (lists.length === 0) {
      return fail("transcript-not-found");
    }

    const visibleLists = lists.filter(
      list => list.getClientRects().length > 0
    );

    if (visibleLists.length === 0) {
      return fail("transcript-not-open");
    }

    if (visibleLists.length !== 1) {
      return fail("ambiguous-transcript");
    }

    const domRows = [
      ...visibleLists[0].querySelectorAll(
        ":scope > li.transcript-list-item"
      )
    ];

    if (domRows.length === 0) {
      return fail("empty-transcript");
    }

    rows = domRows.map(row => ({
      text: row.querySelector(".timeline .text")
        ?.textContent ?? "",

      timestamp: row.querySelector(".user-info-right .time")
        ?.textContent.trim() ?? null
    }));
  }

  const transcript = [];

  let currentGroup = null;
  let timestampCount = 0;
  let previousSeconds = -1;

  for (const row of rows) {
    const text = row.text.replace(/\s+/g, " ").trim();

    if (!text) {
      return fail("missing-caption");
    }

    if (row.timestamp !== null) {
      const parsed = parseTimestamp(row.timestamp.trim());

      if (!parsed) {
        return fail("invalid-timestamp");
      }

      if (parsed.seconds < previousSeconds) {
        return fail("non-monotonic-timestamps");
      }

      previousSeconds = parsed.seconds;
      timestampCount++;

      currentGroup = {
        timestamp: parsed.timestamp,
        text,
        captionCount: 1
      };

      transcript.push(currentGroup);

    } else {
      if (!currentGroup) {
        return fail("unanchored-caption");
      }

      currentGroup.text += " " + text;
      currentGroup.captionCount++;
    }
  }

  return {
    status: "ok",
    provider: "zoom",
    title: (
      collected !== null ? collected.title : doc.title
    ) || "Zoom Lecture",

    // Exclude private recording identifiers and parameters.
    url: url.origin,

    transcript,

    // Match the existing extension behaviour.
    importantMoments: [],

    metadata: {
      layout: collected !== null ? "virtual" : "standard",
      captionCount: rows.length,
      timestampCount,
      groupCount: transcript.length,
      timestampPrecision:
        timestampCount === rows.length
          ? "caption-start"
          : "group-start"
    }
  };
}
