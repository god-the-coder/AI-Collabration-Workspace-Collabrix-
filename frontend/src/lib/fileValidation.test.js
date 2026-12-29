import assert from "node:assert/strict";
import test from "node:test";
import { MAX_UPLOAD_BYTES, validateUploadFile } from "./fileValidation.js";

test("validateUploadFile enforces size limits and blocked extensions", () => {
  assert.equal(validateUploadFile(null).valid, false);

  const tooBig = { name: "video.mp4", size: MAX_UPLOAD_BYTES + 1 };
  assert.equal(validateUploadFile(tooBig).valid, false);
  assert.match(validateUploadFile(tooBig).error, /50 MB/);

  const exe = { name: "installer.EXE", size: 1024 };
  assert.equal(validateUploadFile(exe).valid, false);
  assert.match(validateUploadFile(exe).error, /\.exe/);

  const ok = { name: "design.png", size: 2048 };
  assert.deepEqual(validateUploadFile(ok), { valid: true, error: null });
});
