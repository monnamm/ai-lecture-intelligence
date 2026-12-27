import test from "node:test";
import assert from "node:assert/strict";
import { detectPlatform } from "../providers/detector.mjs";

const cases = [
  [
    "HUJI European Panopto",
    "https://huji.cloud.panopto.eu/Panopto/Pages/Viewer.aspx",
    "legacy"
  ],
  [
    "Deceptive Panopto suffix",
    "https://panopto.eu.example.com/Panopto/Pages/Viewer.aspx",
    "unsupported"
  ],
  [
    "Deceptive Panopto prefix",
    "https://fakepanopto.com/Panopto/Pages/Viewer.aspx",
    "unsupported"
  ],
  [
    "Unrelated HTTPS website",
    "https://www.example.com/video",
    "unsupported"
  ],
  [
    "Insecure Panopto recording",
    "http://huji.cloud.panopto.eu/Panopto/Pages/Viewer.aspx",
    "unsupported"
  ],
  [
    "Embedded Panopto credentials",
    "https://user:password@huji.cloud.panopto.eu/",
    "unsupported"
  ],
  [
    "Non-standard Zoom port",
    "https://zoom.us:8443/rec/play/example",
    "unsupported"
  ],
  [
    "Non-standard Panopto port",
    "https://huji.cloud.panopto.eu:8443/",
    "unsupported"
  ],
  [
    "Unrelated HTTP website",
    "http://example.com/video",
    "unsupported"
  ],

  [
    "University Zoom recording",
    "https://ariel-ac-il.zoom.us/rec/play/example",
    "zoom-recording"
  ],
  [
    "Zoom shared recording",
    "https://zoom.us/rec/share/example",
    "zoom-recording"
  ],
  [
    "Zoom live meeting",
    "https://zoom.us/j/123456789",
    "zoom-unsupported"
  ],
  [
    "Panopto compatibility",
    "https://university.panopto.com/Panopto/Pages/Viewer.aspx",
    "legacy"
  ],
  [
    "Deceptive Zoom domain",
    "https://zoom.us.example.com/rec/play/example",
    "unsupported"
  ],
  [
    "Invalid URL",
    "not-a-url",
    "unsupported"
  ],
  [
    "Insecure Zoom URL",
    "http://zoom.us/rec/play/example",
    "unsupported"
  ],
  [
    "Unsupported protocol",
    "javascript:void(0)",
    "unsupported"
  ],
  [
    "Embedded URL credentials",
    "https://user:password@zoom.us/rec/play/example",
    "unsupported"
  ]
];

for (const [name, url, expected] of cases) {
  test(name, () => {
    assert.equal(detectPlatform(url), expected);
  });
}
