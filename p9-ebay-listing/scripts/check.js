// Retained JavaScript seller-card comparison, usable with exported Tabbit data.
const fs = require("node:fs");

function readRows(path) {
  const { cards } = JSON.parse(fs.readFileSync(path, "utf8"));
  if (!Array.isArray(cards) || !cards.length) throw Error("Expected non-empty cards array");
  const rows = new Map();
  for (const row of cards) {
    if (!Array.isArray(row) || row.length !== 4) throw Error("Expected four fields per card");
    const [id] = row;
    if (typeof id !== "string" || !/^\d+$/.test(id) || rows.has(id)) {
      throw Error("Invalid or duplicate item ID in " + path);
    }
    rows.set(id, row);
  }
  return rows;
}

function check(plan, ...pages) {
  if (!pages.length) throw Error("Pass plan.json and at least one Active snapshot");
  const expected = readRows(plan);
  const live = new Map();
  for (const page of pages) {
    for (const [id, row] of readRows(page)) {
      if (live.has(id)) throw Error("Repeated Active item across pages");
      live.set(id, row);
    }
  }
  const review = [];
  for (const [id, row] of expected) {
    const [, title, qty, sale] = row;
    if (typeof title !== "string" || !title.trim() || Array.from(title).length > 80)
      throw Error("Invalid title for " + id);
    if (typeof qty !== "string" || !/^[1-9]\d*$/.test(qty))
      throw Error("Invalid quantity for " + id);
    if (typeof sale !== "string" || !/^£(?!0\.00 )\d+\.\d{2} Buy It Now(?: Or Best Offer)?$/.test(sale))
      throw Error("Invalid seller terms for " + id);
    if (row.some((value, index) => live.get(id)?.[index] !== value)) review.push(id);
  }
  console.log(JSON.stringify({checked: expected.size, review}));
  return Number(review.length > 0);
}

try {
  process.exitCode = check(...process.argv.slice(2));
} catch (error) {
  console.error(error.message);
  process.exitCode = 2;
}
