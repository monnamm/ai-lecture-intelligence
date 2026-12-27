import test from "node:test";
import assert from "node:assert/strict";

import {
  collectVirtualZoomRows
} from "../providers/zoom-virtual.mjs";

const url = "https://university.zoom.us/rec/play/example";
const noWait = async () => {};

function fixture({
  visible = true,
  missingIndex = null,
  temporarilyMissingIndex = null,
  recoverIndex = null,
  initialTop = 150
} = {}) {
  const total = 12;
  const rowHeight = 50;
  let reachedBottom = false;

  function makeRow(index, inactive = false) {
    return {
      parentElement: {
        style: {
          transform:
            `translateY(${inactive ? -9999 : index * rowHeight}px)`
        },
        getAttribute(name) {
          return name === "data-index"
            ? String(index)
            : null;
        }
      },

      getAttribute() {
        return null;
      },

      getBoundingClientRect() {
        return { height: rowHeight };
      },

      querySelector(selector) {
        if (selector === ".timeline .text") {
          return {
            textContent: inactive
              ? "Inactive recycled content"
              : "Repeated caption"
          };
        }

        if (
          selector === ".user-info-right .time" &&
          index % 4 === 0
        ) {
          return { textContent: "00:00:10" };
        }

        return null;
      }
    };
  }

  const scroller = {
    scrollTop: initialTop,
    scrollHeight: total * rowHeight,
    clientHeight: 100,

    getClientRects() {
      return visible ? [{}] : [];
    },

    querySelectorAll() {
      const start = Math.max(
        0,
        Math.floor(this.scrollTop / rowHeight) - 1
      );

      const end = Math.min(
        total - 1,
        Math.ceil(
          (this.scrollTop + this.clientHeight) / rowHeight
        ) + 1
      );

      if (
        this.scrollTop >=
        this.scrollHeight - this.clientHeight
      ) {
        reachedBottom = true;
      }

      const rows = [makeRow(start, true)];

      for (let index = start; index <= end; index++) {
        if (
          index !== missingIndex &&
          !(
            index === temporarilyMissingIndex &&
            this.scrollTop < 200
          ) &&
          !(index === recoverIndex && !reachedBottom)
        ) {
          rows.push(makeRow(index));
        }
      }

      return rows;
    }
  };

  const doc = {
    querySelectorAll() {
      return [scroller];
    }
  };

  return { doc, scroller };
}

test("Collects every virtualised caption in index order", async () => {
  const { doc } = fixture();

  const result = await collectVirtualZoomRows(
    doc, url, noWait
  );

  assert.equal(result.status, "ok");
  assert.equal(result.captionCount, 12);

  assert.deepEqual(
    result.rows.map(row => row.index),
    Array.from({ length: 12 }, (_, index) => index)
  );
});

test("Ignores inactive recycled elements", async () => {
  const { doc } = fixture();

  const result = await collectVirtualZoomRows(
    doc, url, noWait
  );

  assert.equal(result.status, "ok");

  assert.ok(result.rows.every(
    row => row.text === "Repeated caption"
  ));
});

test("Preserves genuinely repeated captions", async () => {
  const { doc } = fixture();

  const result = await collectVirtualZoomRows(
    doc, url, noWait
  );

  assert.equal(result.rows.length, 12);
});

test("Restores original scroll position", async () => {
  const { doc, scroller } = fixture();

  const result = await collectVirtualZoomRows(
    doc, url, noWait
  );

  assert.equal(result.status, "ok");
  assert.equal(scroller.scrollTop, 150);
});

test("Rejects missing caption indices", async () => {
  const { doc, scroller } = fixture({
    missingIndex: 5
  });

  const result = await collectVirtualZoomRows(
    doc, url, noWait
  );

  assert.notEqual(result.status, "ok");
  assert.equal(result.rows.length, 0);
  assert.equal(scroller.scrollTop, 150);
});

test("Rejects a closed transcript panel", async () => {
  const { doc } = fixture({ visible: false });

  const result = await collectVirtualZoomRows(
    doc, url, noWait
  );

  assert.equal(
    result.status,
    "virtual-scroller-unavailable"
  );
});

test("Rejects a non-Zoom domain", async () => {
  const { doc } = fixture();

  const result = await collectVirtualZoomRows(
    doc,
    "https://zoom.us.example.com/rec/play/example",
    noWait
  );

  assert.equal(result.status, "unsupported-page");
});


test("Recovers captions from overlapping sparse windows", async () => {
  const { doc } = fixture({
    temporarilyMissingIndex: 5
  });

  const result = await collectVirtualZoomRows(
    doc, url, noWait
  );

  assert.equal(result.status, "ok");
  assert.equal(result.captionCount, 12);
  assert.equal(result.rows[5].index, 5);
});

test("Backtracks to recover a missing caption", async () => {
  const { doc, scroller } = fixture({
    recoverIndex: 5
  });

  const result = await collectVirtualZoomRows(
    doc, url, noWait
  );

  assert.equal(result.status, "ok");
  assert.equal(result.captionCount, 12);
  assert.equal(result.rows[5].index, 5);
  assert.equal(scroller.scrollTop, 150);
});
