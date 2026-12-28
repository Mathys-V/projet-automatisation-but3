(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.QrUtils = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  const MAX_FILE_BYTES = 5 * 1024 * 1024;
  const ALLOWED_MIME_TYPES = new Set([
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
  ]);

  function computeEan13Checksum(digits12) {
    if (typeof digits12 !== "string" || !/^\d{12}$/.test(digits12)) {
      return null;
    }
    let sum = 0;
    for (let i = 0; i < 12; i++) {
      const digit = Number(digits12[i]);
      sum += i % 2 === 0 ? digit : digit * 3;
    }
    return (10 - (sum % 10)) % 10;
  }

  function isValidEan13(code) {
    if (typeof code !== "string" || !/^\d{13}$/.test(code)) {
      return false;
    }
    const expected = computeEan13Checksum(code.slice(0, 12));
    return expected === Number(code[12]);
  }

  function validateImageFile(file) {
    if (!file) {
      return { valid: false, error: "Veuillez sélectionner une image." };
    }
    const mime = (file.type || "").toLowerCase();
    if (!ALLOWED_MIME_TYPES.has(mime)) {
      return {
        valid: false,
        error: "Format non supporté. Utilisez PNG, JPEG ou WEBP.",
      };
    }
    if (typeof file.size !== "number" || file.size <= 0) {
      return { valid: false, error: "Le fichier sélectionné est vide." };
    }
    if (file.size > MAX_FILE_BYTES) {
      return {
        valid: false,
        error: "Image trop volumineuse (maximum 5 Mo).",
      };
    }
    return { valid: true, error: null };
  }

  function validateManualCode(rawCode, type) {
    const code = typeof rawCode === "string" ? rawCode.trim() : "";
    if (!code) {
      return { valid: false, normalized: "", error: "Veuillez saisir un code." };
    }
    if (code.length > 255) {
      return {
        valid: false,
        normalized: code,
        error: "Le code dépasse la limite de 255 caractères.",
      };
    }
    if (type === "EAN13") {
      if (!/^\d{13}$/.test(code)) {
        return {
          valid: false,
          normalized: code,
          error: "Un code EAN13 doit contenir exactement 13 chiffres.",
        };
      }
      if (!isValidEan13(code)) {
        return {
          valid: false,
          normalized: code,
          error: "Clé de contrôle (checksum) EAN13 invalide.",
        };
      }
    }
    return { valid: true, normalized: code, error: null };
  }

  function formatPrice(value) {
    const num = Number(value);
    if (!Number.isFinite(num)) {
      return "—";
    }
    return `${num.toFixed(2).replace(".", ",")} €`;
  }

  function formatDate(isoString) {
    if (!isoString) return "—";
    const d = new Date(isoString);
    if (Number.isNaN(d.getTime())) return String(isoString);
    return d.toLocaleString("fr-FR", {
      dateStyle: "short",
      timeStyle: "medium",
    });
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  return {
    MAX_FILE_BYTES,
    ALLOWED_MIME_TYPES,
    computeEan13Checksum,
    isValidEan13,
    validateImageFile,
    validateManualCode,
    formatPrice,
    formatDate,
    escapeHtml,
  };
});
