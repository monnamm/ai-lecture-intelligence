import { detectImportantMoments } from "./providers/important-moments.mjs";
import { createRecordingRunner } from "./providers/recording-guard.mjs";
import { verifyPublicSourceOrigin } from "./providers/export-source.mjs";
import { detectPlatform } from "./providers/detector.mjs";
import { extractZoomTranscript } from "./providers/zoom.mjs";
import { collectVirtualZoomRows } from "./providers/zoom-virtual.mjs";
import { collectZoomVttResource } from "./providers/zoom-vtt-source.mjs";
import { parseZoomVtt } from "./providers/zoom-vtt.mjs";


function cleanFileName(name) {
  return name
    .replace(/[\\/:*?"<>|]/g, "")
    .replace(/\s+/g, "_")
    .slice(0, 80);
}

function buildTextFile(data) {
  let output = "";

  output += `Lecture Title: ${data.title}\n`;
  output += `Source: ${data.url}\n`;
  output += `Total Transcript Lines: ${data.transcript.length}\n`;
  output += `Important Moments Found: ${data.importantMoments.length}\n\n`;

  if (data.provider === "zoom") {
    output += "Provider: Zoom\n";
    output += `Caption Segments: ${data.metadata.captionCount}\n`;
    output += `Timestamp Groups: ${data.metadata.groupCount}\n`;
    output += `Timestamp Precision: ${data.metadata.timestampPrecision}\n`;
    output += `Extraction Method: ${data.metadata.layout}\n`;
    output += "Coverage: Loaded captions; completeness not verified.\n\n";
  }

  output += "====================================\n";
  output += "IMPORTANT MOMENTS WITH CONTEXT\n";
  output += "====================================\n\n";

  if (!data.importantMoments || data.importantMoments.length === 0) {
    output += "No important phrases detected.\n";
  } else {
    data.importantMoments.forEach((moment, index) => {
      output += `--- Important Moment ${index + 1} ---\n`;
      output += `Timestamp: [${moment.timestamp}]\n`;
      output += `Detected phrase: ${moment.detectedPhrase}\n\n`;

      output += "Context:\n";
      moment.context.forEach(line => {
        output += `[${line.timestamp}] ${line.text}\n`;
      });

      output += "\n";
    });
  }

  output += "\n\n====================================\n";
  output += "FULL TRANSCRIPT\n";
  output += "====================================\n\n";

  data.transcript.forEach(line => {
    output += `[${line.timestamp}] ${line.text}\n`;
  });

  return output;
}

function downloadTextFile(text, title) {
  const blob = new Blob([text], {
    type: "text/plain;charset=utf-8"
  });

  const url = URL.createObjectURL(blob);
  const safeTitle = cleanFileName(title || "Panopto_Lecture");

  const a = document.createElement("a");
  a.href = url;
  a.download = `${safeTitle}_transcript.txt`;

  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);

  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function extractTranscriptDirectly() {

  function timestampToSeconds(timestamp) {
    const parts = timestamp.split(":").map(Number);

    if (parts.length === 2) {
      return parts[0] * 60 + parts[1];
    }

    if (parts.length === 3) {
      return parts[0] * 3600 + parts[1] * 60 + parts[2];
    }

    return Infinity;
  }

  function normalizeText(text) {
    return text
      .toLowerCase()
      .replace(/[^\p{L}\p{N}\s]/gu, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function removeDuplicates(lines) {
    const cleaned = [];
    const seen = new Set();

    for (const line of lines) {
      const normalized = normalizeText(line.text);

      if (!normalized || normalized.length < 3) continue;

      const key = `${line.timestamp}-${normalized}`;

      if (seen.has(key)) continue;

      seen.add(key);

      cleaned.push({
        timestamp: line.timestamp,
        text: line.text.trim()
      });
    }

    return cleaned;
  }

  function mergeNearbyDuplicates(lines) {
    const merged = [];

    for (const line of lines) {
      const last = merged[merged.length - 1];

      if (
        last &&
        last.timestamp === line.timestamp &&
        normalizeText(last.text) === normalizeText(line.text)
      ) {
        continue;
      }

      merged.push(line);
    }

    return merged;
  }

  // Extract only real caption entries from Panopto
  const captionRows = document.querySelectorAll(
    "#transcriptTabPane ul.event-tab-list[aria-label='Captions'] li.index-event"
  );

  const transcript = [];

  for (const row of captionRows) {
    const textElement = row.querySelector(".event-text");
    const timeElement = row.querySelector(".event-time");

    if (!textElement || !timeElement) continue;

    const timestamp = timeElement.textContent.trim();

    // Read caption spans only, excluding hidden controls
    const captionText = [...textElement.querySelectorAll("span")]
      .map(span => span.textContent.trim())
      .filter(Boolean)
      .join(" ")
      .replace(/\s+/g, " ")
      .trim();

    if (!/^\d{1,2}:\d{2}(?::\d{2})?$/.test(timestamp)) continue;
    if (captionText.length < 3) continue;

    transcript.push({
      timestamp,
      text: captionText
    });
  }

  // Clean transcript
  let cleanedTranscript = removeDuplicates(transcript);

  cleanedTranscript.sort(
    (a, b) =>
      timestampToSeconds(a.timestamp) -
      timestampToSeconds(b.timestamp)
  );

  cleanedTranscript = mergeNearbyDuplicates(cleanedTranscript);

  return {
    title: document.title,
    url: window.location.origin,
    transcript: cleanedTranscript,
    importantMoments: []
  };
}

document.getElementById("extractBtn").addEventListener("click", async () => {
  const status = document.getElementById("status");
  const button = document.getElementById("extractBtn");

  if (button.disabled) return;

  button.disabled = true;
  status.textContent = "Extracting...";

  try {
    const [tab] = await chrome.tabs.query({
      active: true,
      currentWindow: true
    });

    if (!tab || !tab.id) {
      status.textContent = "No active tab found.";
      return;
    }

    const platform = detectPlatform(tab.url);

    if (platform === "unsupported") {
      status.textContent = "Unsupported page.";
      return;
    }

    if (platform === "zoom-unsupported") {
      status.textContent =
        "Open a recorded Zoom lecture first.";
      return;
    }

    const extractor =
      platform === "zoom-recording"
        ? collectZoomVttResource
        : extractTranscriptDirectly;

    const runExtractor = await createRecordingRunner(
      chrome.scripting,
      tab.id,
      tab.url
    );

    let results = await runExtractor(extractor);

    let data = results[0]?.result;

    if (platform === "zoom-recording") {
      const parsed = data?.status === "ok"
        ? parseZoomVtt(data.vtt)
        : null;

      if (
        parsed?.status === "ok" &&
        data.url === new URL(tab.url).origin
      ) {
        const cues = parsed.cues;

        data = {
          status: "ok",
          provider: "zoom",
          title: data.title,
          url: data.url,
          transcript: cues,
          importantMoments: [],

          metadata: {
            layout: "vtt",
            captionCount: cues.length,
            timestampCount: cues.length,
            groupCount: cues.length,
            timestampPrecision: "caption-start-second",
            sourceTimestampPrecision: "milliseconds"
          }
        };

      } else {
        const documentId = results[0]?.documentId;

        if (!documentId) {
          status.textContent =
            "Cannot verify the recording document.";
          return;
        }

        status.textContent =
          "Trying the Zoom transcript panel...";

        results = await runExtractor(
          extractZoomTranscript
        );

        data = results[0]?.result;
      }
    }

    if (
      platform === "zoom-recording" &&
      data?.status === "transcript-not-found"
    ) {
      const documentId = results[0]?.documentId;

      if (!documentId) {
        status.textContent =
          "Cannot verify the recording document.";
        return;
      }

      status.textContent =
        "Scanning Zoom transcript. Keep this popup open...";

      const virtualResults = await runExtractor(
        collectVirtualZoomRows
      );

      const collected = virtualResults[0]?.result;

      if (collected?.status === "ok") {
        data = extractZoomTranscript(
          null,
          tab.url,
          collected
        );
      } else {
        data = collected;
      }
    }
    if (platform === "zoom-recording") {
      if (!data || data.status !== "ok") {
        const messages = {
          "transcript-not-open":
            "Open the Zoom audio transcript panel first.",
          "transcript-not-found":
            "No Zoom transcript is available.",
          "empty-transcript":
            "The Zoom transcript is empty.",
          "unanchored-caption":
            "Zoom timestamps are incomplete.",
          "invalid-timestamp":
            "Zoom returned an invalid timestamp.",
          "non-monotonic-timestamps":
            "Zoom timestamps are out of order.",
          "missing-caption":
            "Zoom transcript contains missing captions.",
          "ambiguous-transcript":
            "Multiple Zoom transcripts were detected.",
          "virtual-scroller-unavailable":
            "Open the Zoom transcript panel and retry.",
          "virtual-window-unverified":
            "Could not verify a transcript section.",
          "virtual-coverage-incomplete":
            "Transcript scan incomplete. No file exported.",
          "virtual-caption-changed":
            "Transcript changed during extraction.",
          "virtual-start-unverified":
            "Could not verify the transcript beginning.",
          "virtual-scan-timeout":
            "Transcript scanning timed out.",
          "virtual-scroll-stalled":
            "Transcript scrolling stalled.",
          "virtual-step-limit":
            "Transcript scan exceeded its safety limit."
        };

        status.textContent =
          messages[data?.status] ||
          "Zoom transcript extraction failed.";

        if (
          [
            "virtual-window-unverified",
            "virtual-coverage-incomplete"
          ].includes(data?.status) &&
          data.diagnostic
        ) {
          status.textContent +=
            " Debug: " + JSON.stringify(data.diagnostic);
        }

        return;
      }
    }

    if (!data || !data.transcript || data.transcript.length === 0) {
      status.textContent = "No transcript found.";
      return;
    }

    const publicSource = verifyPublicSourceOrigin(
      data.url,
      tab.url
    );

    if (!publicSource) {
      status.textContent =
        "Cannot verify the transcript source.";
      return;
    }

    data = {
      ...data,
      importantMoments: detectImportantMoments(
        data.transcript
      )
    };

    const text = buildTextFile({
      ...data,
      url: publicSource
    });

    downloadTextFile(text, data.title);

    if (data.provider === "zoom") {
      if (data.metadata.layout === "vtt") {
        status.textContent =
          `Downloaded ${data.metadata.captionCount} ` +
          "individually timestamped Zoom captions.";
      } else {
        status.textContent =
          `Downloaded ${data.metadata.captionCount} captions ` +
          `in ${data.metadata.groupCount} timestamp groups.`;
      }
    } else {
      status.textContent =
        `Downloaded ${data.transcript.length} lines. ` +
        `Important: ${data.importantMoments.length}`;
    }

  } catch (err) {
    console.error("Transcript extraction failed.");
    status.textContent = "Extraction failed.";
  } finally {
    button.disabled = false;
  }
});
