export function detectPlatform(rawUrl) {
  if (typeof rawUrl !== "string") {
    return "unsupported";
  }

  let url;

  try {
    url = new URL(rawUrl);
  } catch {
    return "unsupported";
  }

  // Recording platforms must use HTTPS.
  if (url.protocol !== "https:") {
    return "unsupported";
  }

  if (url.username || url.password || url.port) {
    return "unsupported";
  }

  const host = url.hostname.toLowerCase();

  function belongsToDomain(domain) {
    return host === domain ||
      host.endsWith("." + domain);
  }

  if (belongsToDomain("zoom.us")) {
    const pathParts = url.pathname.split("/");

    if (
      pathParts[0] === "" &&
      pathParts[1] === "rec" &&
      ["play", "share"].includes(pathParts[2]) &&
      Boolean(pathParts[3])
    ) {
      return "zoom-recording";
    }

    return "zoom-unsupported";
  }

  const isPanopto =
    belongsToDomain("panopto.com") ||
    belongsToDomain("panopto.eu");

  if (isPanopto) {
    return "legacy";
  }

  // Future platform providers can be registered here.
  // Unknown websites must not enter the Panopto extractor.
  return "unsupported";
}
