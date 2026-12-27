export async function collectZoomVttResource(
  doc = document,
  currentLocation = location,
  perf = performance,
  fetcher = fetch
) {
  const fail = status => ({ status });

  let page;

  try {
    page = new URL(currentLocation.href);
  } catch {
    return fail("unsupported-page");
  }

  if (
    page.protocol !== "https:" ||
    page.port ||
    page.username ||
    page.password ||
    !(page.hostname === "zoom.us" ||
      page.hostname.endsWith(".zoom.us")) ||
    !/^\/rec\/(?:play|share)\/[^/]+/.test(page.pathname)
  ) {
    return fail("unsupported-page");
  }

  const panelOpen = [
    ...doc.querySelectorAll(".audio-transcript")
  ].some(panel =>
    panel.getClientRects().length > 0
  );

  if (!panelOpen) {
    return fail("transcript-not-open");
  }

  const navigation =
    perf.getEntriesByType("navigation")[0];

  try {
    const original = new URL(navigation?.name);

    if (
      original.origin !== page.origin ||
      original.pathname !== page.pathname ||
      original.search !== page.search
    ) {
      return fail("vtt-navigation-unverified");
    }
  } catch {
    return fail("vtt-navigation-unverified");
  }

  const candidates = new Map();

  for (const entry of perf.getEntriesByType("resource")) {
    if (
      !["xmlhttprequest", "fetch"].includes(
        entry.initiatorType
      )
    ) {
      continue;
    }

    let resource;

    try {
      resource = new URL(entry.name);
    } catch {
      continue;
    }

    if (
      resource.origin !== page.origin ||
      resource.username ||
      resource.password ||
      resource.hash ||
      !resource.pathname.endsWith("/vtt") ||
      resource.searchParams.getAll("type").length !== 1 ||
      resource.searchParams.get("type") !== "transcript"
    ) {
      continue;
    }

    candidates.set(resource.href, resource);
  }

  if (candidates.size === 0) {
    return fail("vtt-resource-not-found");
  }

  if (candidates.size !== 1) {
    return fail("vtt-resource-ambiguous");
  }

  const resource = candidates.values().next().value;

  const controller = new AbortController();

  const timer = setTimeout(
    () => controller.abort(),
    10000
  );

  try {
    const response = await fetcher(resource.href, {
      method: "GET",
      mode: "same-origin",
      credentials: "same-origin",
      redirect: "error",
      signal: controller.signal
    });

    if (
      response.status !== 200 ||
      response.redirected ||
      (
        response.url &&
        new URL(response.url).href !== resource.href
      )
    ) {
      return fail("vtt-resource-unavailable");
    }

    if (!response.body) {
      return fail("vtt-empty-response");
    }

    const reader = response.body.getReader();

    const decoder = new TextDecoder("utf-8", {
      fatal: true
    });

    let size = 0;
    let content = "";

    while (true) {
      const { done, value } = await reader.read();

      if (done) break;

      size += value.byteLength;

      if (size > 5000000) {
        controller.abort();
        return fail("vtt-response-too-large");
      }

      content += decoder.decode(value, {
        stream: true
      });
    }

    content += decoder.decode();

    if (!/^\uFEFF?WEBVTT(?:[ \t]|\r?\n|$)/.test(content)) {
      return fail("vtt-invalid-response");
    }

    if (currentLocation.href !== page.href) {
      return fail("vtt-page-changed");
    }

    return {
      status: "ok",
      title: doc.title || "Zoom Lecture",
      url: page.origin,
      vtt: content
    };

  } catch {
    return fail("vtt-request-failed");

  } finally {
    clearTimeout(timer);
  }
}
