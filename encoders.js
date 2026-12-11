/*
 * Encoder gambar murni JavaScript untuk Image Converter Web.
 * Tidak bergantung pada DOM, sehingga bisa diuji dengan Node.js.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ImageEncoders = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const encoder = new TextEncoder();

  function concatBytes(chunks) {
    let length = 0;
    for (const chunk of chunks) length += chunk.length;
    const result = new Uint8Array(length);
    let offset = 0;
    for (const chunk of chunks) {
      result.set(chunk, offset);
      offset += chunk.length;
    }
    return result;
  }

  /** Ratakan RGBA ke RGB dengan latar putih. */
  function flattenWhite(rgba) {
    const pixels = rgba.length / 4;
    const rgb = new Uint8Array(pixels * 3);
    for (let i = 0, j = 0; i < rgba.length; i += 4, j += 3) {
      const alpha = rgba[i + 3] / 255;
      rgb[j] = Math.round(rgba[i] * alpha + 255 * (1 - alpha));
      rgb[j + 1] = Math.round(rgba[i + 1] * alpha + 255 * (1 - alpha));
      rgb[j + 2] = Math.round(rgba[i + 2] * alpha + 255 * (1 - alpha));
    }
    return rgb;
  }

  /* ------------------------------------------------------------------ BMP */
  function encodeBMP(image) {
    const { width, height } = image;
    if (!width || !height) throw new Error("Ukuran gambar tidak valid.");

    const rgb = flattenWhite(image.data);
    const rowSize = (width * 3 + 3) & ~3;
    const pixelOffset = 54;
    const fileSize = pixelOffset + rowSize * height;
    const buffer = new ArrayBuffer(fileSize);
    const view = new DataView(buffer);
    const bytes = new Uint8Array(buffer);

    bytes[0] = 0x42; // B
    bytes[1] = 0x4d; // M
    view.setUint32(2, fileSize, true);
    view.setUint32(10, pixelOffset, true);

    view.setUint32(14, 40, true); // ukuran DIB header
    view.setInt32(18, width, true);
    view.setInt32(22, height, true);
    view.setUint16(26, 1, true); // planes
    view.setUint16(28, 24, true); // bit per piksel
    view.setUint32(30, 0, true); // tanpa kompresi
    view.setUint32(34, rowSize * height, true);
    view.setInt32(38, 2835, true); // ~72 DPI
    view.setInt32(42, 2835, true);
    view.setUint32(46, 0, true);
    view.setUint32(50, 0, true);

    for (let y = 0; y < height; y++) {
      const sourceRow = (height - 1 - y) * width * 3;
      const targetRow = pixelOffset + y * rowSize;
      for (let x = 0; x < width; x++) {
        const source = sourceRow + x * 3;
        const target = targetRow + x * 3;
        bytes[target] = rgb[source + 2];
        bytes[target + 1] = rgb[source + 1];
        bytes[target + 2] = rgb[source];
      }
    }

    return bytes;
  }

  /* ----------------------------------------------------------------- TIFF */
  function encodeTIFF(image) {
    const { width, height } = image;
    if (!width || !height) throw new Error("Ukuran gambar tidak valid.");

    const rgb = flattenWhite(image.data);
    const entryCount = 14;
    const ifdOffset = 8;
    const ifdSize = 2 + entryCount * 12 + 4;
    const bitsOffset = ifdOffset + ifdSize; // 182
    const xResOffset = bitsOffset + 6; // 188
    const yResOffset = xResOffset + 8; // 196
    const softwareOffset = yResOffset + 8; // 204
    const software = encoder.encode("Image Converter Web\0"); // 20 byte
    const pixelOffset = softwareOffset + software.length; // 224
    const pixelBytes = width * height * 3;

    const buffer = new ArrayBuffer(pixelOffset + pixelBytes);
    const view = new DataView(buffer);
    const bytes = new Uint8Array(buffer);

    bytes[0] = 0x49; // I
    bytes[1] = 0x49; // I
    view.setUint16(2, 42, true);
    view.setUint32(4, ifdOffset, true);

    view.setUint16(ifdOffset, entryCount, true);
    let offset = ifdOffset + 2;

    function entry(tag, type, count, value) {
      view.setUint16(offset, tag, true);
      view.setUint16(offset + 2, type, true);
      view.setUint32(offset + 4, count, true);
      if (type === 3 && count === 1) {
        view.setUint16(offset + 8, value, true);
        view.setUint16(offset + 10, 0, true);
      } else {
        view.setUint32(offset + 8, value, true);
      }
      offset += 12;
    }

    entry(256, 4, 1, width); // ImageWidth
    entry(257, 4, 1, height); // ImageLength
    entry(258, 3, 3, bitsOffset); // BitsPerSample
    entry(259, 3, 1, 1); // Compression: none
    entry(262, 3, 1, 2); // Photometric: RGB
    entry(273, 4, 1, pixelOffset); // StripOffsets
    entry(277, 3, 1, 3); // SamplesPerPixel
    entry(278, 4, 1, height); // RowsPerStrip
    entry(279, 4, 1, pixelBytes); // StripByteCounts
    entry(282, 5, 1, xResOffset); // XResolution
    entry(283, 5, 1, yResOffset); // YResolution
    entry(284, 3, 1, 1); // PlanarConfiguration
    entry(296, 3, 1, 2); // ResolutionUnit: inch
    entry(305, 2, software.length, softwareOffset); // Software

    view.setUint32(offset, 0, true); // next IFD

    view.setUint16(bitsOffset, 8, true);
    view.setUint16(bitsOffset + 2, 8, true);
    view.setUint16(bitsOffset + 4, 8, true);

    view.setUint32(xResOffset, 72, true);
    view.setUint32(xResOffset + 4, 1, true);
    view.setUint32(yResOffset, 72, true);
    view.setUint32(yResOffset + 4, 1, true);

    bytes.set(software, softwareOffset);
    bytes.set(rgb, pixelOffset);

    return bytes;
  }

  /* ------------------------------------------------------------------ ICO */
  function encodeICO(frames) {
    if (!frames.length) throw new Error("Tidak ada frame ICO.");

    const headerSize = 6 + frames.length * 16;
    const total = headerSize + frames.reduce((sum, frame) => sum + frame.png.length, 0);
    const bytes = new Uint8Array(total);
    const view = new DataView(bytes.buffer);

    view.setUint16(0, 0, true);
    view.setUint16(2, 1, true);
    view.setUint16(4, frames.length, true);

    let dataOffset = headerSize;
    frames.forEach((frame, index) => {
      const size = frame.size;
      const pos = 6 + index * 16;
      bytes[pos] = size >= 256 ? 0 : size;
      bytes[pos + 1] = size >= 256 ? 0 : size;
      bytes[pos + 2] = 0;
      bytes[pos + 3] = 0;
      view.setUint16(pos + 4, 1, true);
      view.setUint16(pos + 6, 32, true);
      view.setUint32(pos + 8, frame.png.length, true);
      view.setUint32(pos + 12, dataOffset, true);
      bytes.set(frame.png, dataOffset);
      dataOffset += frame.png.length;
    });

    return bytes;
  }

  /* ------------------------------------------------------------------ GIF */
  const CUBE_LEVELS = [0, 51, 102, 153, 204, 255];

  function buildGifPalette() {
    const palette = [];
    for (const r of CUBE_LEVELS) {
      for (const g of CUBE_LEVELS) {
        for (const b of CUBE_LEVELS) {
          palette.push([r, g, b]);
        }
      }
    }
    for (let i = 0; i < 40; i++) {
      const gray = Math.round((i * 255) / 39);
      palette.push([gray, gray, gray]);
    }
    return palette.slice(0, 256);
  }

  const GIF_PALETTE = buildGifPalette();

  class BitWriter {
    constructor() {
      this.bits = 0;
      this.count = 0;
      this.bytes = [];
    }

    write(value, size) {
      this.bits |= value << this.count;
      this.count += size;
      while (this.count >= 8) {
        this.bytes.push(this.bits & 0xff);
        this.bits >>>= 8;
        this.count -= 8;
      }
    }

    finish() {
      if (this.count > 0) this.bytes.push(this.bits & 0xff);
      return Uint8Array.from(this.bytes);
    }
  }

  function lzwEncode(indices, minCodeSize) {
    const clearCode = 1 << minCodeSize;
    const endCode = clearCode + 1;
    let codeSize = minCodeSize + 1;
    let nextCode = endCode + 1;
    let dictionary = new Map();
    const writer = new BitWriter();

    writer.write(clearCode, codeSize);
    let prefix = indices[0];

    for (let i = 1; i < indices.length; i++) {
      const value = indices[i];
      const key = (prefix << 8) | value;
      const existing = dictionary.get(key);

      if (existing !== undefined) {
        prefix = existing;
        continue;
      }

      writer.write(prefix, codeSize);

      if (nextCode < 4096) {
        dictionary.set(key, nextCode);
        nextCode += 1;
        if (nextCode === 1 << codeSize && codeSize < 12) {
          codeSize += 1;
        }
      } else {
        writer.write(clearCode, codeSize);
        dictionary = new Map();
        codeSize = minCodeSize + 1;
        nextCode = endCode + 1;
      }

      prefix = value;
    }

    writer.write(prefix, codeSize);
    writer.write(endCode, codeSize);
    return writer.finish();
  }

  function quantizeGif(rgb, pixelCount) {
    const indices = new Uint8Array(pixelCount);
    const lookup = new Int16Array(32768).fill(-1);
    const palette = GIF_PALETTE;

    for (let p = 0; p < pixelCount; p++) {
      const pos = p * 3;
      const r = rgb[pos];
      const g = rgb[pos + 1];
      const b = rgb[pos + 2];
      const key = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3);

      let index = lookup[key];
      if (index < 0) {
        let best = 0;
        let bestDistance = Infinity;
        for (let i = 0; i < palette.length; i++) {
          const dr = r - palette[i][0];
          const dg = g - palette[i][1];
          const db = b - palette[i][2];
          const distance = dr * dr * 2 + dg * dg * 4 + db * db * 3;
          if (distance < bestDistance) {
            bestDistance = distance;
            best = i;
            if (distance === 0) break;
          }
        }
        index = best;
        lookup[key] = index;
      }

      indices[p] = index;
    }

    return indices;
  }

  function encodeGIF(image) {
    const { width, height } = image;
    if (!width || !height) throw new Error("Ukuran gambar tidak valid.");
    if (width > 65535 || height > 65535) {
      throw new Error("GIF hanya mendukung ukuran hingga 65535 piksel.");
    }

    const rgb = flattenWhite(image.data);
    const indices = quantizeGif(rgb, width * height);
    const compressed = lzwEncode(indices, 8);

    const chunks = [];
    const header = new Uint8Array(13);
    header.set(encoder.encode("GIF89a"), 0);
    const headerView = new DataView(header.buffer);
    headerView.setUint16(6, width, true);
    headerView.setUint16(8, height, true);
    header[10] = 0xf7; // global color table 256 warna
    header[11] = 0; // background index
    header[12] = 0; // aspect ratio
    chunks.push(header);

    const palette = new Uint8Array(768);
    for (let i = 0; i < 256; i++) {
      const color = GIF_PALETTE[i] || [0, 0, 0];
      palette[i * 3] = color[0];
      palette[i * 3 + 1] = color[1];
      palette[i * 3 + 2] = color[2];
    }
    chunks.push(palette);

    chunks.push(new Uint8Array([0x21, 0xf9, 0x04, 0x00, 0x00, 0x00, 0x00, 0x00]));

    const descriptor = new Uint8Array(10);
    descriptor[0] = 0x2c;
    const descriptorView = new DataView(descriptor.buffer);
    descriptorView.setUint16(5, width, true);
    descriptorView.setUint16(7, height, true);
    chunks.push(descriptor);

    chunks.push(new Uint8Array([8]));

    for (let offset = 0; offset < compressed.length; offset += 255) {
      const block = compressed.slice(offset, offset + 255);
      chunks.push(new Uint8Array([block.length]));
      chunks.push(block);
    }
    chunks.push(new Uint8Array([0, 0x3b]));

    return concatBytes(chunks);
  }

  /* ------------------------------------------------------------------ ZIP */
  const CRC_TABLE = (() => {
    const table = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let value = i;
      for (let bit = 0; bit < 8; bit++) {
        value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
      }
      table[i] = value >>> 0;
    }
    return table;
  })();

  function crc32(bytes) {
    let crc = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) {
      crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
    }
    return (crc ^ 0xffffffff) >>> 0;
  }

  function dosDateTime(date) {
    const year = Math.max(1980, date.getFullYear());
    return {
      time:
        (date.getHours() << 11) |
        (date.getMinutes() << 5) |
        Math.floor(date.getSeconds() / 2),
      date: ((year - 1980) << 9) | ((date.getMonth() + 1) << 5) | date.getDate(),
    };
  }

  function buildZip(entries) {
    if (!entries.length) throw new Error("Tidak ada berkas untuk diunduh.");
    const stamp = dosDateTime(new Date());
    const localChunks = [];
    const centralChunks = [];
    let offset = 0;

    for (const entry of entries) {
      const name = encoder.encode(entry.name);
      const data = entry.data;
      const checksum = crc32(data);
      const flags = 0x0800;

      const local = new Uint8Array(30 + name.length);
      const localView = new DataView(local.buffer);
      localView.setUint32(0, 0x04034b50, true);
      localView.setUint16(4, 20, true);
      localView.setUint16(6, flags, true);
      localView.setUint16(8, 0, true); // stored
      localView.setUint16(10, stamp.time, true);
      localView.setUint16(12, stamp.date, true);
      localView.setUint32(14, checksum, true);
      localView.setUint32(18, data.length, true);
      localView.setUint32(22, data.length, true);
      localView.setUint16(26, name.length, true);
      localView.setUint16(28, 0, true);
      local.set(name, 30);

      localChunks.push(local, data);

      const central = new Uint8Array(46 + name.length);
      const centralView = new DataView(central.buffer);
      centralView.setUint32(0, 0x02014b50, true);
      centralView.setUint16(4, 20, true);
      centralView.setUint16(6, 20, true);
      centralView.setUint16(8, flags, true);
      centralView.setUint16(10, 0, true);
      centralView.setUint16(12, stamp.time, true);
      centralView.setUint16(14, stamp.date, true);
      centralView.setUint32(16, checksum, true);
      centralView.setUint32(20, data.length, true);
      centralView.setUint32(24, data.length, true);
      centralView.setUint16(28, name.length, true);
      centralView.setUint16(30, 0, true);
      centralView.setUint16(32, 0, true);
      centralView.setUint16(34, 0, true);
      centralView.setUint16(36, 0, true);
      centralView.setUint32(38, 0, true);
      centralView.setUint32(42, offset, true);
      central.set(name, 46);

      centralChunks.push(central);
      offset += local.length + data.length;
    }

    const centralDirectory = concatBytes(centralChunks);
    const end = new Uint8Array(22);
    const endView = new DataView(end.buffer);
    endView.setUint32(0, 0x06054b50, true);
    endView.setUint16(8, entries.length, true);
    endView.setUint16(10, entries.length, true);
    endView.setUint32(12, centralDirectory.length, true);
    endView.setUint32(16, offset, true);

    return concatBytes([...localChunks, centralDirectory, end]);
  }

  return {
    encodeBMP,
    encodeTIFF,
    encodeICO,
    encodeGIF,
    buildZip,
    flattenWhite,
  };
});
