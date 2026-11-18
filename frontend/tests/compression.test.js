import assert from "node:assert/strict";
import test from "node:test";
import { getCompressionResult, getTargetSizeBytes } from "../src/utils/compression.js";

const job = (input, output) => ({
  operation: "compress",
  status: "completed",
  input_size_bytes: input,
  output_size_bytes: output
});

test("target sizes support decimal KB and MB and reject invalid values", () => {
  assert.equal(getTargetSizeBytes(500, "KB"), 500000);
  assert.equal(getTargetSizeBytes("1.5", "MB"), 1500000);
  assert.equal(getTargetSizeBytes("0.000001", "MB"), 1);
  for (const value of ["", 0, -1, "abc", Infinity, "0.0000001", 1e20]) {
    assert.equal(getTargetSizeBytes(value, "MB"), null);
  }
  assert.equal(getTargetSizeBytes(1, "GB"), null);
});

test("target results compare actual byte sizes and keep the best file downloadable", () => {
  const met = getCompressionResult({ ...job(2000, 1000), target_size_bytes: 1000 });
  assert.equal(met.title, "Your PDF meets the target size");
  assert.equal(met.canDownload, true);
  const missed = getCompressionResult({ ...job(2000, 1001), target_size_bytes: 1000 });
  assert.equal(missed.title, "Target size could not be reached");
  assert.equal(missed.canDownload, true);
  assert.match(missed.message, /smallest available file/);
  const unchanged = getCompressionResult({ ...job(1000, 1000), target_size_bytes: 1000 });
  assert.equal(unchanged.reduced, false);
  assert.equal(unchanged.canDownload, true);
  assert.match(unchanged.message, /already within/);
  const unreachable = getCompressionResult({ ...job(1000, 1000), target_size_bytes: 1 });
  assert.equal(unreachable.title, "Target size could not be reached");
  assert.equal(unreachable.canDownload, true);
});

test("compression results calculate savings from actual file sizes", () => {
  const result = getCompressionResult({ ...job(1000, 750), savings_percent: 0 });
  assert.equal(result.reduced, true);
  assert.equal(result.savings, "25% space saved");
});

test("a real reduction never displays as zero percent", () => {
  const result = getCompressionResult(job(1000000, 999999));
  assert.equal(result.reduced, true);
  assert.equal(result.savings, "<0.1% space saved");
});

test("unchanged or larger output is never described as compressed successfully", () => {
  for (const output of [1000, 1100]) {
    const result = getCompressionResult(job(1000, output));
    assert.equal(result.reduced, false);
    assert.equal(result.savings, "No size reduction");
    assert.equal(result.title, "PDF could not be reduced");
    assert.match(result.message, /stronger compression/);
  }
});

test("other operations, pending jobs, and unavailable sizes have no compression result", () => {
  for (const input of [
    null,
    { ...job(1000, 750), operation: "merge" },
    { ...job(1000, 750), status: "processing" },
    job(null, 750), job(1000, null), job(0, 0), job(1000, -1)
  ]) {
    assert.equal(getCompressionResult(input), null);
  }
});
