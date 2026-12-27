export async function collectVirtualZoomRows(
  doc = document,
  rawUrl = location.href,
  wait = ms => new Promise(resolve => setTimeout(resolve, ms))
) {
  const fail = status => ({ status, rows: [] });

  let url;

  try {
    url = new URL(rawUrl);
  } catch {
    return fail("unsupported-page");
  }

  if (
    url.protocol !== "https:" ||
    url.username ||
    url.password ||
    !(url.hostname === "zoom.us" ||
      url.hostname.endsWith(".zoom.us")) ||
    !/^\/rec\/(?:play|share)\/[^/]+/.test(url.pathname)
  ) {
    return fail("unsupported-page");
  }

  const scrollers = [
    ...doc.querySelectorAll(
      ".vue-recycle-scroller.transcript-container"
    )
  ].filter(el =>
    el.getClientRects().length > 0 &&
    el.clientHeight > 0
  );

  if (scrollers.length !== 1) {
    return fail("virtual-scroller-unavailable");
  }

  const scroller = scrollers[0];
  const originalTop = scroller.scrollTop;
  const collected = new Map();
  const positions = new Map();
  const deadline = Date.now() + 90000;

  let windowIssue = null;

  function rejectWindow(reason, details = {}) {
    windowIssue = { reason, ...details };
    return null;
  }

  function readWindow() {
    if (
      !scroller.getClientRects().length ||
      scroller.clientHeight <= 0
    ) {
      return null;
    }

    const items = new Map();

    for (const row of scroller.querySelectorAll(
      ".transcript-list-item"
    )) {
      const view = row.parentElement;

      if (!view) continue;

      const match = view.style.transform.match(
        /^translateY\((-?\d+(?:\.\d+)?)px\)/
      );

      if (!match) {
        return rejectWindow("unexpected-transform");
      }

      const position = Number(match[1]);

      // Ignore inactive recycled elements.
      if (position < 0) continue;

      const rawIndex =
        row.getAttribute("data-index") ??
        view.getAttribute("data-index");

      if (!/^(0|[1-9]\d*)$/.test(rawIndex ?? "")) {
        return rejectWindow("missing-index");
      }

      const index = Number(rawIndex);

      if (!Number.isSafeInteger(index) || index >= 20000) {
        return null;
      }

      const text = row.querySelector(".timeline .text")
        ?.textContent
        ?.replace(/\s+/g, " ")
        .trim();

      const timestamp = row.querySelector(
        ".user-info-right .time"
      )?.textContent.trim() ?? null;

      const height = row.getBoundingClientRect().height;

      if (!text || height <= 0) {
        return rejectWindow("invalid-caption-geometry", {
          index,
          height,
          hasText: Boolean(text)
        });
      }

      const item = {
        index,
        text,
        timestamp,
        position,
        height
      };

      const existing = items.get(index);

      if (
        existing &&
        (existing.text !== text ||
          existing.timestamp !== timestamp)
      ) {
        return null;
      }

      items.set(index, item);
    }

    const sorted = [...items.values()].sort(
      (a, b) => a.index - b.index
    );

    if (!sorted.length) {
      return rejectWindow("no-active-rows");
    }

    // Intermediate windows may be sparse.
    // Validate continuity across the full scan instead.

    const top = scroller.scrollTop;
    const bottom = Math.min(
      scroller.scrollHeight,
      top + scroller.clientHeight
    );

    const tolerance = Math.min(
      32,
      scroller.clientHeight / 8
    );

    const firstPosition = sorted[0].position;
    const lastPosition = Math.max(
      ...sorted.map(item => item.position + item.height)
    );

    if (
      firstPosition > top + tolerance ||
      lastPosition < bottom - tolerance
    ) {
      return rejectWindow("viewport-coverage", {
        top,
        bottom,
        firstPosition,
        lastPosition,
        tolerance
      });
    }

    return {
      top,
      height: scroller.scrollHeight,
      viewport: scroller.clientHeight,
      items: sorted
    };
  }

  async function stableWindow() {
    let previousSignature = null;

    for (let attempt = 0; attempt < 12; attempt++) {
      await wait(70);

      if (Date.now() > deadline) return null;

      const snapshot = readWindow();

      if (!snapshot) {
        previousSignature = null;
        continue;
      }

      const signature = JSON.stringify(snapshot);

      if (signature === previousSignature) {
        return snapshot;
      }

      previousSignature = signature;
      windowIssue = { reason: "unstable-window" };
    }

    return null;
  }

  function mergeWindow(snapshot) {
    for (const item of snapshot.items) {
      const previous = collected.get(item.index);

      if (
        previous &&
        (previous.text !== item.text ||
          previous.timestamp !== item.timestamp)
      ) {
        return false;
      }

      collected.set(item.index, {
        index: item.index,
        text: item.text,
        timestamp: item.timestamp
      });

      positions.set(item.index, item.position);
    }

    return true;
  }

  function missingIndices() {
    if (collected.size === 0) return [];

    const maxIndex = Math.max(...collected.keys());
    const missing = [];

    for (let index = 0; index <= maxIndex; index++) {
      if (!collected.has(index)) {
        missing.push(index);
      }
    }

    return missing;
  }

  function coverageFailure() {
    const missing = missingIndices();

    return {
      ...fail("virtual-coverage-incomplete"),
      diagnostic: {
        collectedCount: collected.size,
        missingCount: missing.length,
        missingIndices: missing.slice(0, 10)
      }
    };
  }

  try {
    scroller.scrollTop = 0;

    for (let step = 0; step < 1000; step++) {
      if (Date.now() > deadline) {
        return fail("virtual-scan-timeout");
      }

      const window = await stableWindow();

      if (!window) {
        return {
          ...fail("virtual-window-unverified"),
          diagnostic: {
            step,
            scrollTop: scroller.scrollTop,
            collectedCount: collected.size,
            issue: windowIssue
          }
        };
      }

      if (
        step === 0 &&
        (window.top > 2 || window.items[0].index !== 0)
      ) {
        return fail("virtual-start-unverified");
      }

      if (!mergeWindow(window)) {
        return fail("virtual-caption-changed");
      }

      const maxTop = Math.max(
        0,
        window.height - window.viewport
      );

      if (window.top >= maxTop - 2) {
        const missing = missingIndices();
        let finalWindow = window;

        if (missing.length > 50) {
          return coverageFailure();
        }

        // Recover missing indices near their neighbours.
        for (const index of missing) {
          if (collected.has(index)) continue;

          if (Date.now() > deadline) {
            return fail("virtual-scan-timeout");
          }

          let lower = index - 1;
          let upper = index + 1;

          const lastIndex = Math.max(...collected.keys());

          while (lower >= 0 && !positions.has(lower)) {
            lower--;
          }

          while (
            upper <= lastIndex &&
            !positions.has(upper)
          ) {
            upper++;
          }

          const lowerPosition = positions.get(lower);
          const upperPosition = positions.get(upper);

          const neighbours = [
            lowerPosition,
            upperPosition
          ].filter(Number.isFinite);

          if (!neighbours.length) {
            return coverageFailure();
          }

          const centre = neighbours.reduce(
            (total, position) => total + position, 0
          ) / neighbours.length;

          const viewport = scroller.clientHeight;

          for (const offset of [
            -1.5, -1, -0.5, 0, 0.5, 1, 1.5
          ]) {
            if (Date.now() > deadline) {
              return fail("virtual-scan-timeout");
            }

            scroller.scrollTop = Math.max(
              0,
              Math.min(
                scroller.scrollHeight - viewport,
                centre + offset * viewport
              )
            );

            const recoveryWindow = await stableWindow();

            if (!recoveryWindow) continue;

            if (!mergeWindow(recoveryWindow)) {
              return fail("virtual-caption-changed");
            }

            if (collected.has(index)) break;
          }
        }

        if (missing.length > 0) {
          scroller.scrollTop = Math.max(
            0,
            scroller.scrollHeight - scroller.clientHeight
          );

          finalWindow = await stableWindow();

          if (!finalWindow) {
            return coverageFailure();
          }

          if (!mergeWindow(finalWindow)) {
            return fail("virtual-caption-changed");
          }
        }

        const rows = [...collected.values()].sort(
          (a, b) => a.index - b.index
        );

        const lastVisibleIndex =
          finalWindow.items.at(-1).index;

        const finalMaxTop = Math.max(
          0,
          finalWindow.height - finalWindow.viewport
        );

        if (
          finalWindow.top < finalMaxTop - 2 ||
          !rows.length ||
          rows.at(-1).index !== lastVisibleIndex ||
          rows.some((row, index) => row.index !== index)
        ) {
          return coverageFailure();
        }

        return {
          status: "ok",
          layout: "virtual",
          title: doc.title || "Zoom Lecture",
          url: url.origin,
          coverage: "rendered-index-range-verified",
          captionCount: rows.length,
          rows
        };
      }

      const nextTop = Math.min(
        maxTop,
        window.top +
          Math.max(1, Math.floor(window.viewport * 0.65))
      );

      if (nextTop <= window.top) {
        return fail("virtual-scroll-stalled");
      }

      scroller.scrollTop = nextTop;
    }

    return fail("virtual-step-limit");

  } finally {
    scroller.scrollTop = originalTop;
  }
}
