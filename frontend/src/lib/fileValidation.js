export const MAX_UPLOAD_BYTES = 50 * 1024 * 1024; // 50 MB

export const BLOCKED_EXTENSIONS = new Set([
  "exe",
  "bat",
  "cmd",
  "sh",
  "msi",
  "ps1",
  "vbs",
  "com",
  "scr",
  "pif",
  "jar",
]);

export function validateUploadFile(file) {
  if (!file) {
    return { valid: false, error: "Please select a file." };
  }
  if (typeof file.size === "number" && file.size > MAX_UPLOAD_BYTES) {
    return {
      valid: false,
      error: "File is too large. Maximum upload size is 50 MB.",
    };
  }
  const name = file.name || "";
  const ext = name.includes(".") ? name.split(".").pop().toLowerCase() : "";
  if (ext && BLOCKED_EXTENSIONS.has(ext)) {
    return {
      valid: false,
      error: `Files with .${ext} extension are not permitted.`,
    };
  }
  return { valid: true, error: null };
}
