import assert from "node:assert/strict";
import { test } from "node:test";
import type { MediaItem } from "@/lib/api";
import {
  filterRequests,
  paginate,
  parseFilters,
  totalSize,
} from "./requests.ts";

function item(
  id: number,
  title: string,
  days: number | null,
  extra: { type?: "movie" | "tv"; mine?: boolean; extended?: boolean } = {}
): MediaItem {
  return {
    request: {
      id,
      type: extra.type ?? "movie",
      tmdb_id: null,
      requester: null,
      requested_at: `2024-01-0${id}`,
    },
    media: {
      id,
      title,
      poster: null,
      backdrop: null,
      seasons: [],
      size_on_disk: id * 10,
      available_since: null,
      available: days !== null,
      episodes_available: 0,
      episodes_total: 0,
    },
    retention:
      days === null
        ? null
        : {
            days_left: days,
            remind: days > 0 && days <= 7,
            delete: days <= 0,
            extended: extra.extended ?? false,
            reminder_sent: false,
          },
    mine: extra.mine ?? false,
  };
}

const items = [
  item(1, "Brazil", null, { mine: true }),
  item(2, "Alien", 20, { extended: true }),
  item(3, "Cheers", 5, { type: "tv", mine: true }),
  item(4, "Alien 3", 0),
];
const ids = (filters: Parameters<typeof filterRequests>[1]) =>
  filterRequests(items, filters).map((i) => i.request.id);

test("sorts by soonest deletion, processing last", () => {
  assert.deepEqual(ids({}), [4, 3, 2, 1]);
  assert.deepEqual(ids({ sort: "title" }), [2, 4, 1, 3]);
  assert.deepEqual(ids({ sort: "size" }), [4, 3, 2, 1]);
  assert.deepEqual(ids({ sort: "requested" }), [4, 3, 2, 1]);
});

test("filters combine", () => {
  assert.deepEqual(ids({ show: "leaving" }), [4, 3]);
  assert.deepEqual(ids({ show: "leaving", mine: true }), [3]);
  assert.deepEqual(ids({ show: "processing" }), [1]);
  assert.deepEqual(ids({ show: "extended" }), [2]);
  assert.deepEqual(ids({ q: " ALIEN ", type: "movie" }), [4, 2]);
});

test("drops invalid URL values", () => {
  const parsed = parseFilters({
    q: 2012,
    type: "book",
    mine: "x",
    sort: "size",
  });
  assert.equal(parsed.q, "2012");
  assert.equal(parsed.type, undefined);
  assert.equal(parsed.mine, undefined);
  assert.equal(parsed.sort, "size");
});

test("clamps pages", () => {
  assert.deepEqual(paginate([1, 2, 3], 9, 2), { page: 2, items: [3] });
  assert.deepEqual(paginate([], 1, 2), { page: 1, items: [] });
});

test("counts shared media once", () => {
  const again = { ...items[1], request: { ...items[1].request, id: 9 } };
  assert.equal(totalSize([items[1], again, items[0]]), 30);
});
