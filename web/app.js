/* global ImageEncoders */
(function () {
  "use strict";

  const { encodeBMP, encodeTIFF, encodeGIF, encodeICO, buildZip } = ImageEncoders;

  const FORMATS = {
    webp: {
      key: "webp",
      label: "WebP",
      ext: ".webp",
      mime: "image/webp",
      lossy: true,
      alpha: true,
      hint: "Modern, ukuran kecil, dan mendukung transparansi.",
    },
    jpg: {
      key: "jpg",
      label: "JPG",
      ext: ".jpg",
      mime: "image/jpeg",
      lossy: true,
      alpha: false,
      hint: "Paling kompatibel. Latar transparan akan diisi putih.",
    },
    png: {
      key: "png",
      label: "PNG",
      ext: ".png",
      mime: "image/png",
      lossy: false,
      alpha: true,
      hint: "Lossless dan mempertahankan transparansi.",
    },
    bmp: {
      key: "bmp",
      label: "BMP",
      ext: ".bmp",
      mime: "image/bmp",
      lossy: false,
      alpha: false,
      hint: "Bitmap tidak terkompresi. Latar transparan diisi putih.",
    },
    gif: {
      key: "gif",
      label: "GIF",
      ext: ".gif",
      mime: "image/gif",
      lossy: false,
      alpha: false,
      hint: "Satu frame dengan palet 256 warna. Animasi tidak dipertahankan.",
    },
    tiff: {
      key: "tiff",
      label: "TIFF",
      ext: ".tiff",
      mime: "image/tiff",
      lossy: false,
      alpha: false,
      hint: "TIFF RGB tidak terkompresi, cocok untuk kebutuhan cetak.",
    },
    ico: {
      key: "ico",
      label: "ICO",
      ext: ".ico",
      mime: "image/x-icon",
      lossy: false,
      alpha: true,
      hint: "Ikon Windows hingga 256 px, transparansi didukung.",
    },
  };

  const MAX_FILE_BYTES = 50 * 1024 * 1024;
  const MAX_PIXELS = 64_000_000;
  const MAX_SIDE = 16384;
  const SUPPORTED_EXT = /\.(jpe?g|png|webp|gif|bmp|tiff?|ico|avif|heic|heif)$/i;

  // HEIC/HEIF bukan format yang bisa didekode browser secara native, jadi kami
  // memuat decoder heic2any dari CDN hanya saat benar-benar dibutuhkan.
  const HEIC_EXT = /\.(heic|heif)$/i;
  const HEIC_MIME = /^image\/(heic|heif)$/i;
  const HEIC2ANY_URL =
    "https://cdn.jsdelivr.net/npm/heic2any@0.0.4/dist/heic2any.min.js";
  const TRANSPARENT_PIXEL =
    "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";

  let heic2anyPromise = null;

  const state = {
    items: [],
    busy: false,
    nextId: 1,
    webpSupported: true,
  };

  // "original" mengikuti ukuran sumber; "ps4" memaksa 1920×1080 dengan crop.
  let activePreset = "original";

  const $ = (selector) => document.querySelector(selector);

  const el = {
    dropzone: $("#dropzone"),
    fileInput: $("#fileInput"),
    addMore: $("#addMore"),
    clearAll: $("#clearAll"),
    fileList: $("#fileList"),
    emptyState: $("#emptyState"),
    fileCount: $("#fileCount"),
    summary: $("#summary"),
    formatGrid: $("#formatGrid"),
    formatHint: $("#formatHint"),
    quality: $("#quality"),
    qualityValue: $("#qualityValue"),
    qualityField: $("#qualityField"),
    qualityHint: $("#qualityHint"),
    width: $("#width"),
    height: $("#height"),
    aspect: $("#aspect"),
    resetSize: $("#resetSize"),
    convertBtn: $("#convertBtn"),
    downloadAll: $("#downloadAll"),
    progressWrap: $("#progressWrap"),
    progressBar: $("#progressBar"),
    statusText: $("#statusText"),
    toastContainer: $("#toastContainer"),
    themeToggle: $("#themeToggle"),
    dropError: $("#dropError"),
  };

  /* ------------------------------------------------------------------ utils */
  function formatBytes(bytes) {
    if (!Number.isFinite(bytes) || bytes < 0) return "—";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function extensionOf(name) {
    const match = /\.([^.]+)$/.exec(name);
    return match ? match[1].toUpperCase() : "IMG";
  }

  function baseName(name) {
    const dot = name.lastIndexOf(".");
    return dot > 0 ? name.slice(0, dot) : name;
  }

  function sanitizeName(name) {
    return name.replace(/[\\/:*?"<>|]+/g, "-").trim() || "gambar";
  }

  function outputName(fileName, format) {
    return `${sanitizeName(baseName(fileName))}${format.ext}`;
  }

  function uniqueName(name, used) {
    if (!used.has(name)) {
      used.add(name);
      return name;
    }
    const dot = name.lastIndexOf(".");
    const stem = dot > 0 ? name.slice(0, dot) : name;
    const ext = dot > 0 ? name.slice(dot) : "";
    let index = 2;
    let candidate = `${stem}-${index}${ext}`;
    while (used.has(candidate)) {
      index += 1;
      candidate = `${stem}-${index}${ext}`;
    }
    used.add(candidate);
    return candidate;
  }

  function toast(message, type = "info") {
    const node = document.createElement("div");
    node.className = `toast toast-${type}`;
    node.setAttribute("role", "status");
    node.textContent = message;
    el.toastContainer.appendChild(node);
    requestAnimationFrame(() => node.classList.add("is-visible"));
    window.setTimeout(() => {
      node.classList.remove("is-visible");
      window.setTimeout(() => node.remove(), 220);
    }, 4200);
  }

  function setStatus(message) {
    el.statusText.textContent = message;
  }

  /* ------------------------------------------------------------------- theme */
  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("ic-theme", theme);
    const isDark = theme === "dark";
    el.themeToggle.setAttribute("aria-pressed", String(isDark));
    el.themeToggle.setAttribute(
      "aria-label",
      isDark ? "Aktifkan tema terang" : "Aktifkan tema gelap"
    );
  }

  function initTheme() {
    const saved = localStorage.getItem("ic-theme");
    const preferred = window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
    setTheme(saved === "dark" || saved === "light" ? saved : preferred);
  }

  /* --------------------------------------------------------------- decoding */
  function isHeicFile(file) {
    return HEIC_EXT.test(file.name) || HEIC_MIME.test((file.type || "").toLowerCase());
  }

  function loadHeic2Any() {
    if (typeof window.heic2any === "function") {
      return Promise.resolve(window.heic2any);
    }
    if (!heic2anyPromise) {
      heic2anyPromise = new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = HEIC2ANY_URL;
        script.async = true;
        script.onload = () => {
          if (typeof window.heic2any === "function") {
            resolve(window.heic2any);
          } else {
            heic2anyPromise = null;
            reject(new Error("Decoder HEIC tidak tersedia."));
          }
        };
        script.onerror = () => {
          heic2anyPromise = null;
          reject(
            new Error(
              "Gagal memuat decoder HEIC. Periksa koneksi internet lalu coba lagi."
            )
          );
        };
        document.head.appendChild(script);
      });
    }
    return heic2anyPromise;
  }

  async function decodeHeicToBlob(file) {
    setStatus("Mendekode berkas HEIC…");
    const heic2any = await loadHeic2Any();
    const converted = await heic2any({
      blob: file,
      toType: "image/jpeg",
      quality: 0.95,
    });
    const blob = Array.isArray(converted) ? converted[0] : converted;
    if (!blob) throw new Error("Berkas HEIC tidak dapat didekode.");
    return blob;
  }

  async function decodeFile(file) {
    let source = file;
    if (isHeicFile(file)) {
      source = await decodeHeicToBlob(file);
    }

    if ("createImageBitmap" in window) {
      try {
        const bitmap = await createImageBitmap(source, { imageOrientation: "from-image" });
        return { image: bitmap, width: bitmap.width, height: bitmap.height };
      } catch (_error) {
        try {
          const bitmap = await createImageBitmap(source);
          return { image: bitmap, width: bitmap.width, height: bitmap.height };
        } catch (_secondError) {
          // Lanjut ke fallback <img> di bawah.
        }
      }
    }

    return await new Promise((resolve, reject) => {
      const url = URL.createObjectURL(source);
      const image = new Image();
      image.onload = () => {
        URL.revokeObjectURL(url);
        resolve({ image, width: image.naturalWidth, height: image.naturalHeight });
      };
      image.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error("Format gambar tidak didukung oleh browser ini."));
      };
      image.src = url;
    });
  }

  async function ensureDecoded(item) {
    if (item.image) return;
    const decoded = await decodeFile(item.file);
    if (!decoded.width || !decoded.height) {
      throw new Error("Dimensi gambar tidak dapat dibaca.");
    }
    item.image = decoded.image;
    item.width = decoded.width;
    item.height = decoded.height;
    if (item.thumbPending) {
      item.thumbPending = false;
      renderThumbnail(item);
    }
    updateItemRow(item);
  }

  function renderThumbnail(item) {
    if (!item.image || !item.width || !item.height) return;
    const maxSide = 96;
    const scale = Math.min(1, maxSide / Math.max(item.width, item.height));
    const width = Math.max(1, Math.round(item.width * scale));
    const height = Math.max(1, Math.round(item.height * scale));
    const { canvas, context } = makeCanvas(width, height, true);
    context.drawImage(item.image, 0, 0, width, height);
    canvas.toBlob((blob) => {
      if (!blob) return;
      if (item.thumbUrl) URL.revokeObjectURL(item.thumbUrl);
      item.thumbUrl = URL.createObjectURL(blob);
      const thumb = el.fileList.querySelector(`[data-id="${item.id}"] .file-thumb`);
      if (thumb) thumb.src = item.thumbUrl;
    }, "image/png");
  }

  function releaseItem(item) {
    if (item.resultUrl) URL.revokeObjectURL(item.resultUrl);
    if (item.thumbUrl) URL.revokeObjectURL(item.thumbUrl);
    if (item.image && typeof item.image.close === "function") item.image.close();
  }

  /* ---------------------------------------------------------------- file add */
  function isImageFile(file) {
    if (file.type && file.type.startsWith("image/")) return true;
    return SUPPORTED_EXT.test(file.name);
  }

  async function addFiles(fileList) {
    if (state.busy) return;
    const files = Array.from(fileList || []);
    if (!files.length) return;

    let added = 0;
    let rejected = 0;

    for (const file of files) {
      if (!isImageFile(file)) {
        rejected += 1;
        continue;
      }
      if (file.size > MAX_FILE_BYTES) {
        rejected += 1;
        continue;
      }
      const duplicate = state.items.some(
        (item) =>
          item.file.name === file.name &&
          item.file.size === file.size &&
          item.file.lastModified === file.lastModified
      );
      if (duplicate) continue;

      const heic = isHeicFile(file);
      const item = {
        id: state.nextId++,
        file,
        thumbUrl: heic ? null : URL.createObjectURL(file),
        thumbPending: heic,
        image: null,
        width: null,
        height: null,
        status: "queued",
        error: null,
        resultBlob: null,
        resultUrl: null,
        outputName: null,
        resultWidth: null,
        resultHeight: null,
      };
      state.items.push(item);
      added += 1;

      ensureDecoded(item)
        .then(() => updateItemRow(item))
        .catch((error) => {
          item.status = "error";
          item.error = error.message;
          updateItemRow(item);
        });
    }

    el.fileInput.value = "";
    render();
    syncDropError();

    if (added) {
      setStatus(`${added} gambar ditambahkan. Siap dikonversi.`);
    }
    if (rejected) {
      toast(
        `${rejected} berkas dilewati (bukan gambar atau lebih dari 50 MB).`,
        "warning"
      );
    }
    if (!added && !rejected) {
      toast("Semua gambar yang dipilih sudah ada di daftar.", "info");
    }
  }

  function syncDropError() {
    const hasError = state.items.some((item) => item.status === "error" && !item.resultBlob);
    el.dropError.hidden = !hasError;
  }

  function removeItem(item) {
    if (state.busy) return;
    const index = state.items.indexOf(item);
    if (index >= 0) state.items.splice(index, 1);
    const row = el.fileList.querySelector(`[data-id="${item.id}"]`);
    if (row) row.remove();
    releaseItem(item);
    render();
    setStatus("Gambar dihapus dari daftar.");
  }

  function clearFiles() {
    if (state.busy) return;
    for (const item of state.items) releaseItem(item);
    state.items = [];
    render();
    setStatus("Daftar dibersihkan. Tambahkan gambar untuk memulai.");
  }

  /* ----------------------------------------------------------------- render */
  function updateItemRow(item) {
    const row = el.fileList.querySelector(`[data-id="${item.id}"]`);
    if (!row) return;
    updateRowContents(row, item);
  }

  function statusMarkup(item) {
    if (item.status === "processing") {
      return '<span class="spinner" aria-hidden="true"></span><span>Mengonversi…</span>';
    }
    if (item.status === "done") {
      const saved = item.file.size - item.resultBlob.size;
      const percent = item.file.size ? Math.round((saved / item.file.size) * 100) : 0;
      const saving =
        percent > 0
          ? `<span class="saving">−${percent}%</span>`
          : percent < 0
            ? `<span class="growing">+${Math.abs(percent)}%</span>`
            : "";
      return `<span class="dot dot-ok" aria-hidden="true"></span><span>Selesai • ${formatBytes(
        item.resultBlob.size
      )} ${saving}</span>`;
    }
    if (item.status === "error") {
      return `<span class="dot dot-error" aria-hidden="true"></span><span>${escapeHtml(
        item.error || "Gagal dikonversi"
      )}</span>`;
    }
    return '<span class="dot dot-idle" aria-hidden="true"></span><span>Siap dikonversi</span>';
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function updateRowContents(row, item) {
    const status = row.querySelector(".file-status");
    if (status) {
      status.className = `file-status status-${item.status}`;
      status.innerHTML = statusMarkup(item);
    }

    const meta = row.querySelector(".file-meta");
    if (meta) {
      const dimensions =
        item.width && item.height ? `${item.width} × ${item.height}` : "Membaca…";
      const result =
        item.status === "done" && item.resultWidth
          ? ` → ${item.resultWidth} × ${item.resultHeight}`
          : "";
      meta.textContent = `${extensionOf(item.file.name)} • ${dimensions} • ${formatBytes(
        item.file.size
      )}${result}`;
    }

    const actions = row.querySelector(".file-actions");
    if (!actions) return;
    const existing = actions.querySelector(".download-btn");
    if (item.status === "done" && item.resultUrl) {
      if (!existing) {
        const link = document.createElement("a");
        link.className = "icon-btn download-btn";
        link.dataset.action = "download";
        link.innerHTML =
          '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m0 0 4-4m-4 4-4-4M5 21h14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
        actions.insertBefore(link, actions.firstChild);
      }
      const link = actions.querySelector(".download-btn");
      link.href = item.resultUrl;
      link.download = item.outputName;
      link.title = `Unduh ${item.outputName}`;
      link.setAttribute("aria-label", `Unduh ${item.outputName}`);
    } else if (existing) {
      existing.remove();
    }
  }

  function buildRow(item) {
    const row = document.createElement("li");
    row.className = "file-item";
    row.dataset.id = String(item.id);

    const thumb = document.createElement("img");
    thumb.className = "file-thumb";
    thumb.src = item.thumbUrl || TRANSPARENT_PIXEL;
    thumb.alt = "";
    thumb.loading = "lazy";

    const info = document.createElement("div");
    info.className = "file-info";
    const name = document.createElement("p");
    name.className = "file-name";
    name.textContent = item.file.name;
    name.title = item.file.name;
    const meta = document.createElement("p");
    meta.className = "file-meta";
    const status = document.createElement("p");
    status.className = `file-status status-${item.status}`;
    info.append(name, meta, status);

    const actions = document.createElement("div");
    actions.className = "file-actions";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "icon-btn remove-btn";
    remove.dataset.action = "remove";
    remove.title = "Hapus gambar";
    remove.setAttribute("aria-label", `Hapus ${item.file.name}`);
    remove.innerHTML =
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V5h6v2m-8 0 1 13h8l1-13M10 11v5m4-5v5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    actions.appendChild(remove);

    row.append(thumb, info, actions);
    updateRowContents(row, item);
    return row;
  }

  function render() {
    el.fileList.innerHTML = "";
    for (const item of state.items) {
      el.fileList.appendChild(buildRow(item));
    }

    const hasFiles = state.items.length > 0;
    el.fileList.hidden = !hasFiles;
    el.emptyState.hidden = hasFiles;

    const totalBytes = state.items.reduce((sum, item) => sum + item.file.size, 0);
    el.fileCount.textContent = `${state.items.length} file`;
    el.summary.textContent = hasFiles
      ? `${state.items.length} gambar • ${formatBytes(totalBytes)}`
      : "Belum ada gambar";

    el.clearAll.disabled = !hasFiles || state.busy;
    el.addMore.disabled = state.busy;
    el.convertBtn.disabled = !hasFiles || state.busy;
    el.downloadAll.disabled =
      state.busy || !state.items.some((item) => item.status === "done");

    syncDropError();
  }

  /* ---------------------------------------------------------------- settings */
  function currentFormat() {
    const checked = el.formatGrid.querySelector('input[name="format"]:checked');
    return FORMATS[checked ? checked.value : "webp"];
  }

  function updateFormatUI() {
    const format = currentFormat();
    el.formatHint.textContent = format.hint;

    const qualityEnabled = format.lossy;
    el.quality.disabled = !qualityEnabled;
    el.qualityField.classList.toggle("is-disabled", !qualityEnabled);
    el.qualityHint.textContent = qualityEnabled
      ? "Berlaku untuk JPG dan WebP."
      : "Format ini tidak memakai pengaturan kualitas.";
  }

  function parseDimension(input, label) {
    const raw = input.value.trim();
    if (!raw) return null;
    const value = Number(raw);
    if (!Number.isFinite(value) || value < 1 || value > MAX_SIDE) {
      throw new Error(`${label} harus berupa angka 1–${MAX_SIDE}.`);
    }
    return Math.round(value);
  }

  function readSettings() {
    try {
      const width = parseDimension(el.width, "Lebar");
      const height = parseDimension(el.height, "Tinggi");
      return {
        format: currentFormat(),
        quality: Number(el.quality.value) / 100,
        width,
        height,
        aspect: el.aspect.checked,
        cover: activePreset === "ps4",
      };
    } catch (error) {
      toast(error.message, "error");
      setStatus(error.message);
      return null;
    }
  }

  function setPreset(preset) {
    activePreset = preset === "ps4" ? "ps4" : "original";
    for (const chip of document.querySelectorAll(".preset-chip")) {
      const isActive = chip.dataset.preset === activePreset;
      chip.classList.toggle("is-active", isActive);
      chip.setAttribute("aria-pressed", String(isActive));
    }

    if (activePreset === "ps4") {
      el.width.value = "1920";
      el.height.value = "1080";
      el.aspect.checked = false;
      const png = el.formatGrid.querySelector('input[value="png"]');
      if (png) png.checked = true;
      updateFormatUI();
      toast(
        "Preset wallpaper PS4 aktif: 1920 × 1080, PNG, gambar di-crop agar pas.",
        "info"
      );
    } else {
      el.width.value = "";
      el.height.value = "";
      el.aspect.checked = true;
    }
  }

  function computeTargetSize(sourceWidth, sourceHeight, settings) {
    let width = settings.width;
    let height = settings.height;
    if (!width && !height) return { width: sourceWidth, height: sourceHeight };

    // Preset wallpaper memakai bingkai tetap; pemotongan ditangani drawCover.
    if (settings.cover) {
      return {
        width: Math.max(1, Math.min(MAX_SIDE, width || sourceWidth)),
        height: Math.max(1, Math.min(MAX_SIDE, height || sourceHeight)),
      };
    }

    if (settings.aspect) {
      if (width && height) {
        const scale = Math.min(width / sourceWidth, height / sourceHeight);
        width = Math.round(sourceWidth * scale);
        height = Math.round(sourceHeight * scale);
      } else if (width) {
        height = Math.round((sourceHeight / sourceWidth) * width);
      } else if (height) {
        width = Math.round((sourceWidth / sourceHeight) * height);
      }
    } else {
      width = width || sourceWidth;
      height = height || sourceHeight;
    }

    return {
      width: Math.max(1, Math.min(MAX_SIDE, width)),
      height: Math.max(1, Math.min(MAX_SIDE, height)),
    };
  }

  /* --------------------------------------------------------------- conversion */
  function canvasToBlob(canvas, mime, quality) {
    return new Promise((resolve, reject) => {
      try {
        canvas.toBlob(
          (blob) => {
            if (!blob) {
              reject(new Error("Browser gagal membuat berkas hasil konversi."));
              return;
            }
            resolve(blob);
          },
          mime,
          quality
        );
      } catch (error) {
        reject(error);
      }
    });
  }

  function makeCanvas(width, height, alpha) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d", { alpha });
    if (!context) throw new Error("Canvas 2D tidak tersedia di browser ini.");
    context.imageSmoothingEnabled = true;
    context.imageSmoothingQuality = "high";
    return { canvas, context };
  }

  function drawContained(context, image, boxWidth, boxHeight) {
    const scale = Math.min(boxWidth / image.width, boxHeight / image.height);
    const width = Math.max(1, Math.round(image.width * scale));
    const height = Math.max(1, Math.round(image.height * scale));
    const x = Math.round((boxWidth - width) / 2);
    const y = Math.round((boxHeight - height) / 2);
    context.drawImage(image, x, y, width, height);
  }

  // Isi seluruh bingkai (crop di tepi) tanpa memutus rasio aspek.
  function drawCover(context, image, boxWidth, boxHeight) {
    const scale = Math.max(boxWidth / image.width, boxHeight / image.height);
    const width = Math.max(1, Math.round(image.width * scale));
    const height = Math.max(1, Math.round(image.height * scale));
    const x = Math.round((boxWidth - width) / 2);
    const y = Math.round((boxHeight - height) / 2);
    context.drawImage(image, x, y, width, height);
  }

  async function encodeIcoFromCanvas(canvas, maxSide) {
    const sizes = [16, 24, 32, 48, 64, 128, 256].filter(
      (size) => size <= Math.max(16, Math.min(256, maxSide))
    );
    if (!sizes.length) sizes.push(16);

    const frames = [];
    for (const size of sizes) {
      const { canvas: iconCanvas, context } = makeCanvas(size, size, true);
      drawContained(context, canvas, size, size);
      const blob = await canvasToBlob(iconCanvas, "image/png");
      frames.push({ size, png: new Uint8Array(await blob.arrayBuffer()) });
    }
    return new Uint8Array(encodeICO(frames));
  }

  async function convertItem(item, settings) {
    const format = settings.format;
    const target = computeTargetSize(item.width, item.height, settings);

    if (target.width * target.height > MAX_PIXELS) {
      throw new Error("Ukuran hasil terlalu besar. Turunkan lebar/tinggi gambar.");
    }

    const { canvas, context } = makeCanvas(target.width, target.height, format.alpha);
    if (!format.alpha) {
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, target.width, target.height);
    }
    if (settings.cover) {
      drawCover(context, item.image, target.width, target.height);
    } else {
      context.drawImage(item.image, 0, 0, target.width, target.height);
    }

    let blob;
    if (format.mime === "image/jpeg" || format.mime === "image/webp" || format.mime === "image/png") {
      blob = await canvasToBlob(canvas, format.mime, format.lossy ? settings.quality : undefined);
    } else {
      await new Promise((resolve) => window.setTimeout(resolve, 10));
      const imageData = context.getImageData(0, 0, target.width, target.height);
      if (format.key === "bmp") {
        const bytes = encodeBMP({
          data: imageData.data,
          width: target.width,
          height: target.height,
        });
        blob = new Blob([bytes], { type: "image/bmp" });
      } else if (format.key === "tiff") {
        const bytes = encodeTIFF({
          data: imageData.data,
          width: target.width,
          height: target.height,
        });
        blob = new Blob([bytes], { type: "image/tiff" });
      } else if (format.key === "gif") {
        const bytes = encodeGIF({
          data: imageData.data,
          width: target.width,
          height: target.height,
        });
        blob = new Blob([bytes], { type: "image/gif" });
      } else if (format.key === "ico") {
        const bytes = await encodeIcoFromCanvas(canvas, Math.max(target.width, target.height));
        blob = new Blob([bytes], { type: "image/x-icon" });
      } else {
        throw new Error("Format output tidak dikenali.");
      }
    }

    return {
      blob,
      name: outputName(item.file.name, format),
      width: target.width,
      height: target.height,
    };
  }

  async function convertAll() {
    if (state.busy || !state.items.length) return;
    const settings = readSettings();
    if (!settings) return;

    state.busy = true;
    setRunningUI(true);
    el.progressWrap.hidden = false;
    el.progressBar.style.width = "0%";

    for (const item of state.items) {
      if (item.resultUrl) {
        URL.revokeObjectURL(item.resultUrl);
        item.resultUrl = null;
      }
      item.resultBlob = null;
      item.outputName = null;
      item.resultWidth = null;
      item.resultHeight = null;
      item.error = null;
      item.status = "queued";
    }
    render();

    let completed = 0;
    const total = state.items.length;

    for (const item of state.items) {
      item.status = "processing";
      updateItemRow(item);
      setStatus(`Mengonversi ${completed + 1} dari ${total}…`);
      el.progressBar.style.width = `${(completed / total) * 100}%`;

      try {
        await ensureDecoded(item);
        const result = await convertItem(item, settings);
        item.resultBlob = result.blob;
        item.resultUrl = URL.createObjectURL(result.blob);
        item.outputName = result.name;
        item.resultWidth = result.width;
        item.resultHeight = result.height;
        item.status = "done";
        completed += 1;
      } catch (error) {
        item.status = "error";
        item.error = error instanceof Error ? error.message : String(error);
      }

      updateItemRow(item);
      el.progressBar.style.width = `${(completed / total) * 100}%`;
    }

    state.busy = false;
    setRunningUI(false);
    render();

    const successCount = state.items.filter((item) => item.status === "done").length;
    const failedCount = total - successCount;
    el.progressBar.style.width = "100%";

    if (successCount) {
      setStatus(
        failedCount
          ? `${successCount} berhasil, ${failedCount} gagal. Periksa pesan pada daftar.`
          : `${successCount} gambar berhasil dikonversi. Unduh satu per satu atau semuanya.`
      );
      toast(
        failedCount
          ? `${successCount} gambar berhasil, ${failedCount} gagal.`
          : `${successCount} gambar berhasil dikonversi.`,
        failedCount ? "warning" : "success"
      );
    } else {
      setStatus("Tidak ada gambar yang berhasil dikonversi.");
      toast("Konversi gagal. Coba format atau ukuran lain.", "error");
    }
  }

  function setRunningUI(running) {
    el.convertBtn.disabled = running;
    el.addMore.disabled = running;
    el.clearAll.disabled = running;
    el.downloadAll.disabled = running;
    el.fileInput.disabled = running;
    el.dropzone.classList.toggle("is-disabled", running);
    el.dropzone.setAttribute("aria-disabled", String(running));
    for (const input of document.querySelectorAll(
      '#formatGrid input, #quality, #width, #height, #aspect, .preset-chip'
    )) {
      input.disabled = running;
    }
    el.convertBtn.textContent = running ? "Sedang mengonversi…" : "Konversi sekarang";
    if (!running) updateFormatUI();
  }

  function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  async function downloadAll() {
    const done = state.items.filter((item) => item.status === "done" && item.resultBlob);
    if (!done.length) return;
    el.downloadAll.disabled = true;
    try {
      setStatus("Menyiapkan berkas ZIP…");
      const used = new Set();
      const entries = [];
      for (const item of done) {
        entries.push({
          name: uniqueName(item.outputName, used),
          data: new Uint8Array(await item.resultBlob.arrayBuffer()),
        });
      }
      const zip = buildZip(entries);
      downloadBlob(new Blob([zip], { type: "application/zip" }), "image-converter.zip");
      setStatus(`${done.length} gambar diunduh sebagai ZIP.`);
      toast("ZIP berhasil dibuat.", "success");
    } catch (error) {
      toast(`Gagal membuat ZIP: ${error.message}`, "error");
    } finally {
      el.downloadAll.disabled = !state.items.some((item) => item.status === "done");
    }
  }

  /* ------------------------------------------------------------------- events */
  el.dropzone.addEventListener("click", () => {
    if (!state.busy) el.fileInput.click();
  });
  el.dropzone.addEventListener("keydown", (event) => {
    if ((event.key === "Enter" || event.key === " ") && !state.busy) {
      event.preventDefault();
      el.fileInput.click();
    }
  });
  el.addMore.addEventListener("click", () => {
    if (!state.busy) el.fileInput.click();
  });
  el.fileInput.addEventListener("change", (event) => addFiles(event.target.files));
  el.clearAll.addEventListener("click", clearFiles);
  el.convertBtn.addEventListener("click", convertAll);
  el.downloadAll.addEventListener("click", downloadAll);

  el.fileList.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    const row = button.closest(".file-item");
    if (!row) return;
    const item = state.items.find((entry) => entry.id === Number(row.dataset.id));
    if (!item) return;
    if (button.dataset.action === "remove") removeItem(item);
  });

  for (const eventName of ["dragenter", "dragover"]) {
    el.dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      if (!state.busy) el.dropzone.classList.add("is-dragging");
    });
  }
  for (const eventName of ["dragleave", "dragend"]) {
    el.dropzone.addEventListener(eventName, () => {
      el.dropzone.classList.remove("is-dragging");
    });
  }
  el.dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    el.dropzone.classList.remove("is-dragging");
    if (!state.busy) addFiles(event.dataTransfer.files);
  });

  // Cegah browser membuka gambar saat berkas dilepas di luar dropzone.
  window.addEventListener("dragover", (event) => event.preventDefault());
  window.addEventListener("drop", (event) => {
    if (event.target === document.body || event.target === document.documentElement) {
      event.preventDefault();
    }
  });

  window.addEventListener("paste", (event) => {
    if (state.busy) return;
    const files = Array.from(event.clipboardData?.files || []).filter(isImageFile);
    if (files.length) {
      event.preventDefault();
      addFiles(files);
      toast("Gambar dari clipboard ditambahkan.", "info");
    }
  });

  el.formatGrid.addEventListener("change", updateFormatUI);
  el.quality.addEventListener("input", () => {
    el.qualityValue.textContent = el.quality.value;
  });
  el.resetSize.addEventListener("click", () => {
    setPreset("original");
    toast("Ukuran direset ke ukuran asli.", "info");
  });

  for (const chip of document.querySelectorAll(".preset-chip")) {
    chip.addEventListener("click", () => {
      if (!state.busy) setPreset(chip.dataset.preset);
    });
  }

  el.themeToggle.addEventListener("click", () => {
    setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });

  /* --------------------------------------------------------------- bootstrap */
  async function detectWebp() {
    if (!HTMLCanvasElement.prototype.toBlob) return true;
    return await new Promise((resolve) => {
      const canvas = document.createElement("canvas");
      canvas.width = 1;
      canvas.height = 1;
      try {
        canvas.toBlob((blob) => resolve(Boolean(blob && blob.type === "image/webp")), "image/webp", 0.8);
      } catch (_error) {
        resolve(false);
      }
    });
  }

  async function init() {
    initTheme();
    updateFormatUI();
    render();

    state.webpSupported = await detectWebp();
    if (!state.webpSupported) {
      const webpInput = el.formatGrid.querySelector('input[value="webp"]');
      const webpLabel = webpInput?.closest("label");
      if (webpInput && webpLabel) {
        webpInput.disabled = true;
        webpLabel.classList.add("is-unavailable");
        webpLabel.title = "Browser ini tidak mendukung pembuatan WebP.";
        const pngInput = el.formatGrid.querySelector('input[value="png"]');
        if (pngInput) pngInput.checked = true;
        updateFormatUI();
        toast("Browser tidak mendukung output WebP. Format PNG dipilih.", "warning");
      }
    }
  }

  init();
})();
