export function parseZoomVtt(input) {
  const fail = status => ({ status, cues: [] });

  if (typeof input !== "string" || input.length > 5000000) {
    return fail("invalid-vtt-input");
  }

  const text = input
    .replace(/^\uFEFF/, "")
    .replace(/\r\n?/g, "\n")
    .trim();

  const blocks = text.split(/\n[ \t]*\n+/);
  const header = blocks.shift()?.split("\n")[0];

  if (!/^WEBVTT(?:[ \t].*)?$/.test(header ?? "")) {
    return fail("invalid-vtt-header");
  }

  const timePattern =
    "(?:\\d{2,}:)?[0-5]\\d:[0-5]\\d\\.\\d{3}";

  const timingPattern = new RegExp(
    `^(${timePattern})[ \\t]+-->[ \\t]+` +
    `(${timePattern})(?:[ \\t]+.*)?$`
  );

  function toMilliseconds(value) {
    const [clock, fraction] = value.split(".");
    const parts = clock.split(":").map(Number);

    return parts.reduce(
      (total, part) => total * 60 + part,
      0
    ) * 1000 + Number(fraction);
  }

  function formatSeconds(milliseconds) {
    const seconds = Math.floor(milliseconds / 1000);

    return [
      Math.floor(seconds / 3600),
      Math.floor((seconds % 3600) / 60),
      seconds % 60
    ].map(value => String(value).padStart(2, "0"))
      .join(":");
  }

  const cues = [];
  let previousStart = -1;

  for (const block of blocks) {
    const lines = block.split("\n");

    if (/^NOTE(?:\s|$)/.test(lines[0])) {
      continue;
    }

    if (
      cues.length === 0 &&
      /^(STYLE|REGION)$/.test(lines[0])
    ) {
      continue;
    }

    let identifier = null;

    if (!lines[0].includes("-->")) {
      identifier = lines.shift().trim();
    }

    const timing = timingPattern.exec(
      lines.shift()?.trim() ?? ""
    );

    if (!timing) {
      return fail("invalid-vtt-timing");
    }

    const startMs = toMilliseconds(timing[1]);
    const endMs = toMilliseconds(timing[2]);

    if (
      !Number.isSafeInteger(startMs) ||
      !Number.isSafeInteger(endMs) ||
      endMs <= startMs ||
      startMs < previousStart
    ) {
      return fail("invalid-vtt-chronology");
    }

    const caption = lines.join(" ")
      .replace(/\s+/g, " ")
      .trim();

    if (!caption) {
      return fail("empty-vtt-caption");
    }

    cues.push({
      identifier,
      timestamp: formatSeconds(startMs),
      startMs,
      endMs,
      text: caption
    });

    previousStart = startMs;

    if (cues.length > 20000) {
      return fail("vtt-cue-limit");
    }
  }

  if (!cues.length) {
    return fail("empty-vtt");
  }

  const hasNumericIds = cues.some(cue =>
    /^\d+$/.test(cue.identifier ?? "")
  );

  if (
    hasNumericIds &&
    cues.some((cue, index) =>
      cue.identifier !== String(index + 1)
    )
  ) {
    return fail("vtt-cue-sequence-incomplete");
  }

  return {
    status: "ok",
    cues,
    metadata: {
      cueCount: cues.length,
      numberedSequenceVerified: hasNumericIds,
      sourceTimestampPrecision: "milliseconds"
    }
  };
}
