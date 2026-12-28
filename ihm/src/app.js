(function () {
  const {
    validateImageFile,
    validateManualCode,
    formatPrice,
    formatDate,
    escapeHtml,
  } = window.QrUtils;

  const API_BASE = "/api";

  // --- Navigation onglets ---
  const tabs = document.querySelectorAll(".tab");
  const panels = document.querySelectorAll(".panel");

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      const target = tab.dataset.tab;
      tabs.forEach((t) => {
        const active = t === tab;
        t.classList.toggle("active", active);
        t.setAttribute("aria-selected", String(active));
      });
      panels.forEach((p) => {
        p.classList.toggle("active", p.id === `tab-${target}`);
      });
      if (target === "products") void loadProducts();
      if (target === "history") void loadHistory();
    });
  });

  // --- Utilitaires d'affichage ---
  function showAlert(el, message, type = "info") {
    el.textContent = message;
    el.className = `alert alert-${type}`;
  }

  function hideAlert(el) {
    el.className = "alert hidden";
    el.textContent = "";
  }

  async function parseJsonSafe(resp) {
    try {
      return await resp.json();
    } catch {
      return null;
    }
  }

  // --- Scanner Image ---
  const dropZone = document.getElementById("drop-zone");
  const imageInput = document.getElementById("image-input");
  const imagePreview = document.getElementById("image-preview");
  const dropLabel = document.getElementById("drop-label");
  const imageSubmit = document.getElementById("image-submit");
  const imageForm = document.getElementById("image-form");
  const scanFeedback = document.getElementById("scan-feedback");
  const resultCard = document.getElementById("result-card");

  let selectedFile = null;

  function selectFile(file) {
    const check = validateImageFile(file);
    if (!check.valid) {
      selectedFile = null;
      imageSubmit.disabled = true;
      imagePreview.classList.add("hidden");
      dropLabel.textContent = "Cliquez ou déposez une image QR / EAN13 ici";
      showAlert(scanFeedback, check.error, "error");
      return;
    }
    hideAlert(scanFeedback);
    selectedFile = file;
    imageSubmit.disabled = false;
    dropLabel.textContent = `${file.name} (${(file.size / 1024).toFixed(1)} Ko)`;
    const reader = new FileReader();
    reader.onload = (e) => {
      imagePreview.src = e.target.result;
      imagePreview.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  }

  imageInput.addEventListener("change", () => {
    if (imageInput.files && imageInput.files[0]) {
      selectFile(imageInput.files[0]);
    }
  });

  dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("dragover");
  });

  dropZone.addEventListener("dragleave", () => {
    dropZone.classList.remove("dragover");
  });

  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      selectFile(e.dataTransfer.files[0]);
    }
  });

  function renderScanResult(data) {
    const product = data.product || {};
    document.getElementById("res-type").textContent = data.type || "QR";
    document.getElementById("res-source").textContent = data.source || "IMAGE";

    const cacheBadge = document.getElementById("res-cache");
    if (data.cache_hit) {
      cacheBadge.textContent = "CACHE HIT";
      cacheBadge.className = "badge badge-hit";
    } else {
      cacheBadge.textContent = "CACHE MISS";
      cacheBadge.className = "badge badge-miss";
    }

    document.getElementById("res-code").textContent = data.code || product.code || "";
    document.getElementById("res-name").textContent = product.nom || "Produit sans nom";
    document.getElementById("res-desc").textContent = product.description || "Aucune description.";
    document.getElementById("res-price").textContent = formatPrice(product.prix);
    document.getElementById("res-stock").textContent = product.stock ?? "—";

    const ocrWrap = document.getElementById("res-ocr-wrap");
    if (data.filter || data.engine) {
      document.getElementById("res-ocr").textContent = [data.filter, data.engine]
        .filter(Boolean)
        .join(" · ");
      ocrWrap.classList.remove("hidden");
    } else {
      ocrWrap.classList.add("hidden");
    }

    resultCard.classList.remove("hidden");
  }

  imageForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!selectedFile) return;

    resultCard.classList.add("hidden");
    showAlert(scanFeedback, "Analyse OCR et recherche en cours...", "info");
    imageSubmit.disabled = true;

    const formData = new FormData();
    formData.append("file", selectedFile);

    try {
      const resp = await fetch(`${API_BASE}/scan/image`, {
        method: "POST",
        body: formData,
      });
      const data = await parseJsonSafe(resp);
      if (!resp.ok) {
        const msg = (data && data.error) || `Erreur HTTP ${resp.status}`;
        showAlert(scanFeedback, msg, "error");
        return;
      }
      hideAlert(scanFeedback);
      renderScanResult(data);
    } catch {
      showAlert(scanFeedback, "Impossible de contacter le serveur (port 8080).", "error");
    } finally {
      imageSubmit.disabled = false;
    }
  });

  // --- Saisie Manuelle ---
  const manualForm = document.getElementById("manual-form");
  const manualType = document.getElementById("manual-type");
  const manualCode = document.getElementById("manual-code");
  const manualSubmit = document.getElementById("manual-submit");

  manualForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const type = manualType.value;
    const check = validateManualCode(manualCode.value, type);
    if (!check.valid) {
      resultCard.classList.add("hidden");
      showAlert(scanFeedback, check.error, "error");
      return;
    }

    resultCard.classList.add("hidden");
    showAlert(scanFeedback, "Validation et recherche en cours...", "info");
    manualSubmit.disabled = true;

    try {
      const resp = await fetch(`${API_BASE}/scan/code`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: check.normalized, type }),
      });
      const data = await parseJsonSafe(resp);
      if (!resp.ok) {
        const msg = (data && data.error) || `Erreur HTTP ${resp.status}`;
        showAlert(scanFeedback, msg, "error");
        return;
      }
      hideAlert(scanFeedback);
      renderScanResult(data);
    } catch {
      showAlert(scanFeedback, "Impossible de contacter le serveur (port 8080).", "error");
    } finally {
      manualSubmit.disabled = false;
    }
  });

  // --- Catalogue Produits ---
  const productsTbody = document.getElementById("products-tbody");
  const productForm = document.getElementById("product-form");
  const productFormTitle = document.getElementById("product-form-title");
  const productFeedback = document.getElementById("product-feedback");
  const prodCode = document.getElementById("prod-code");
  const prodType = document.getElementById("prod-type");
  const prodNom = document.getElementById("prod-nom");
  const prodPrix = document.getElementById("prod-prix");
  const prodStock = document.getElementById("prod-stock");
  const prodDesc = document.getElementById("prod-desc");
  const prodCancel = document.getElementById("prod-cancel");

  let editingCode = null;

  function resetProductForm() {
    editingCode = null;
    productForm.reset();
    prodCode.disabled = false;
    prodType.disabled = false;
    productFormTitle.textContent = "Ajouter un produit";
    prodCancel.classList.add("hidden");
  }

  prodCancel.addEventListener("click", () => {
    resetProductForm();
    hideAlert(productFeedback);
  });

  async function loadProducts() {
    productsTbody.innerHTML = '<tr><td colspan="6" class="empty">Chargement...</td></tr>';
    try {
      const resp = await fetch(`${API_BASE}/products`);
      const data = await parseJsonSafe(resp);
      if (!resp.ok || !Array.isArray(data)) {
        productsTbody.innerHTML =
          '<tr><td colspan="6" class="empty">Erreur lors du chargement du catalogue.</td></tr>';
        return;
      }
      if (data.length === 0) {
        productsTbody.innerHTML = '<tr><td colspan="6" class="empty">Aucun produit enregistré.</td></tr>';
        return;
      }
      productsTbody.innerHTML = data
        .map(
          (p) => `
        <tr>
          <td><code>${escapeHtml(p.code)}</code></td>
          <td><span class="badge badge-info">${escapeHtml(p.type_code)}</span></td>
          <td>${escapeHtml(p.nom)}</td>
          <td>${escapeHtml(formatPrice(p.prix))}</td>
          <td>${escapeHtml(p.stock)}</td>
          <td>
            <button class="btn btn-secondary btn-sm edit-btn" data-code="${escapeHtml(p.code)}">
              Modifier
            </button>
          </td>
        </tr>`
        )
        .join("");

      productsTbody.querySelectorAll(".edit-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = data.find((p) => String(p.code) === btn.dataset.code);
          if (!item) return;
          editingCode = item.code;
          prodCode.value = item.code;
          prodCode.disabled = true;
          prodType.value = item.type_code || "EAN13";
          prodType.disabled = true;
          prodNom.value = item.nom || "";
          prodPrix.value = item.prix ?? 0;
          prodStock.value = item.stock ?? 0;
          prodDesc.value = item.description || "";
          productFormTitle.textContent = `Modifier le produit ${item.code}`;
          prodCancel.classList.remove("hidden");
          hideAlert(productFeedback);
        });
      });
    } catch {
      productsTbody.innerHTML =
        '<tr><td colspan="6" class="empty">Service indisponible.</td></tr>';
    }
  }

  document.getElementById("refresh-products").addEventListener("click", () => {
    void loadProducts();
  });

  productForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const isEdit = editingCode !== null;
    const url = isEdit
      ? `${API_BASE}/products/${encodeURIComponent(editingCode)}`
      : `${API_BASE}/products`;
    const method = isEdit ? "PUT" : "POST";
    const body = isEdit
      ? {
          nom: prodNom.value.trim(),
          description: prodDesc.value.trim() || null,
          prix: Number(prodPrix.value),
          stock: Number(prodStock.value),
        }
      : {
          code: prodCode.value.trim(),
          type_code: prodType.value,
          nom: prodNom.value.trim(),
          description: prodDesc.value.trim() || null,
          prix: Number(prodPrix.value),
          stock: Number(prodStock.value),
        };

    try {
      const resp = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await parseJsonSafe(resp);
      if (!resp.ok) {
        const msg = (data && data.error) || `Erreur HTTP ${resp.status}`;
        showAlert(productFeedback, msg, "error");
        return;
      }
      showAlert(
        productFeedback,
        isEdit
          ? "Produit mis à jour (cache invalidé)."
          : "Produit ajouté au référentiel.",
        "success"
      );
      resetProductForm();
      await loadProducts();
    } catch {
      showAlert(productFeedback, "Impossible de joindre le serveur.", "error");
    }
  });

  // --- Historique des scans ---
  const historyTbody = document.getElementById("history-tbody");
  const historyFeedback = document.getElementById("history-feedback");

  function statusBadgeClass(statut) {
    if (statut === "FOUND") return "badge-found";
    if (statut === "NOT_FOUND") return "badge-not-found";
    return "badge-invalid";
  }

  async function loadHistory() {
    hideAlert(historyFeedback);
    historyTbody.innerHTML = '<tr><td colspan="5" class="empty">Chargement...</td></tr>';
    try {
      const resp = await fetch(`${API_BASE}/scans/history?limit=50`);
      const data = await parseJsonSafe(resp);
      if (!resp.ok || !Array.isArray(data)) {
        showAlert(historyFeedback, "Impossible de charger l'historique.", "error");
        historyTbody.innerHTML = '<tr><td colspan="5" class="empty">Erreur de chargement.</td></tr>';
        return;
      }
      if (data.length === 0) {
        historyTbody.innerHTML = '<tr><td colspan="5" class="empty">Aucun scan enregistré.</td></tr>';
        return;
      }
      historyTbody.innerHTML = data
        .map(
          (s) => `
        <tr>
          <td>${escapeHtml(formatDate(s.scanned_at))}</td>
          <td><code>${escapeHtml(s.code_lu)}</code></td>
          <td><span class="badge badge-info">${escapeHtml(s.type_code)}</span></td>
          <td><span class="badge badge-neutral">${escapeHtml(s.source)}</span></td>
          <td><span class="badge ${statusBadgeClass(s.statut)}">${escapeHtml(s.statut)}</span></td>
        </tr>`
        )
        .join("");
    } catch {
      showAlert(historyFeedback, "Service indisponible.", "error");
      historyTbody.innerHTML = '<tr><td colspan="5" class="empty">Service indisponible.</td></tr>';
    }
  }

  document.getElementById("refresh-history").addEventListener("click", () => {
    void loadHistory();
  });
})();
