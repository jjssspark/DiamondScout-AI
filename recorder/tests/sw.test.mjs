import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const sw = readFileSync(new URL("../sw.js", import.meta.url), "utf8");
const workflow = readFileSync(new URL("../../.github/workflows/recorder-pages.yml", import.meta.url), "utf8");

test("service worker fetches fresh files on install", () => {
  // 브라우저 HTTP 캐시(Pages는 10분)를 거치면 새 캐시에 옛 파일이 섞인다
  assert.match(sw, /cache:\s*"reload"/);
});

test("deploy stamps cache name with commit", () => {
  assert.match(sw, /const CACHE = "ds-recorder-v1";/);
  assert.match(workflow, /ds-recorder-v1/);
  assert.match(workflow, /GITHUB_SHA/);
  assert.match(workflow, /_site\/sw\.js/);
});

test("deploy runs node tests before upload", () => {
  const testAt = workflow.indexOf('node --test "recorder/tests/*.test.mjs"');
  assert.ok(testAt > 0);
  assert.ok(testAt < workflow.indexOf("upload-pages-artifact"));
  assert.match(workflow, /actions\/setup-node@v7/);
});
