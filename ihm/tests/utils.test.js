const test = require("node:test");
const assert = require("node:assert/strict");

const {
  computeEan13Checksum,
  isValidEan13,
  validateImageFile,
  validateManualCode,
  formatPrice,
  escapeHtml,
} = require("../src/utils.js");

test("computeEan13Checksum calcule correctement la clé modulo 10", () => {
  assert.equal(computeEan13Checksum("301762042200"), 3);
  assert.equal(computeEan13Checksum("978020137962"), 4);
  assert.equal(computeEan13Checksum("12345"), null);
  assert.equal(computeEan13Checksum("abcdefghijkl"), null);
});

test("isValidEan13 valide un EAN13 conforme et rejette un checksum faux", () => {
  assert.equal(isValidEan13("3017620422003"), true);
  assert.equal(isValidEan13("3017620422004"), false);
  assert.equal(isValidEan13("301762042200"), false);
});

test("validateImageFile accepte PNG/JPEG/WEBP <= 5 Mo et rejette le reste", () => {
  assert.equal(validateImageFile({ type: "image/png", size: 1024 }).valid, true);
  assert.equal(validateImageFile({ type: "image/jpeg", size: 2048 }).valid, true);
  assert.equal(validateImageFile({ type: "image/webp", size: 512 }).valid, true);

  assert.equal(validateImageFile(null).valid, false);
  assert.equal(validateImageFile({ type: "application/pdf", size: 1024 }).valid, false);
  assert.equal(validateImageFile({ type: "image/png", size: 0 }).valid, false);
  assert.equal(
    validateImageFile({ type: "image/png", size: 5 * 1024 * 1024 + 1 }).valid,
    false
  );
});

test("validateManualCode valide EAN13 et QR correctement", () => {
  const okEan = validateManualCode(" 3017620422003 ", "EAN13");
  assert.equal(okEan.valid, true);
  assert.equal(okEan.normalized, "3017620422003");

  assert.equal(validateManualCode("3017620422009", "EAN13").valid, false);
  assert.equal(validateManualCode("123", "EAN13").valid, false);

  const okQr = validateManualCode("https://example.com/prod/42", "QR");
  assert.equal(okQr.valid, true);
  assert.equal(okQr.normalized, "https://example.com/prod/42");

  assert.equal(validateManualCode("   ", "QR").valid, false);
  assert.equal(validateManualCode("x".repeat(256), "QR").valid, false);
});

test("formatPrice formate les montants en euros", () => {
  assert.equal(formatPrice(3.49), "3,49 €");
  assert.equal(formatPrice(10), "10,00 €");
  assert.equal(formatPrice("invalide"), "—");
});

test("escapeHtml protège contre l'injection HTML/XSS", () => {
  assert.equal(
    escapeHtml('<script>alert("x")</script>'),
    "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;"
  );
});
