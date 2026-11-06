import { performance } from "node:perf_hooks";

const rows = Array.from({ length: 8000 }, (_, index) => ({
  id: index % 2 === 0 ? "strike" : "feint",
  count: index,
}));

const started = performance.now();
const encoded = JSON.stringify(rows);
const parsed = JSON.parse(encoded);
const elapsed = performance.now() - started;

if (parsed.length !== 8000) {
  throw new Error("benchmark parsed the wrong number of rows");
}
console.log(`dashboard bench: 8000 stat rows in ${elapsed.toFixed(2)}ms`);
if (elapsed > 250) {
  throw new Error(`stats shape bench took ${elapsed.toFixed(2)}ms`);
}
