// File identity keeps separate uploads (even identical names) independent and
// retains edits when previews close, files switch, or merge order changes.
const fileRotations = new WeakMap();

export function getOrientationDownloadFilename(filename) {
  const stem = (filename || "document.pdf").replace(/\.pdf$/i, "");
  return `${stem || "document"}-orientation-changed.pdf`;
}

export const normalizeRotation = (angle) => ((angle % 360) + 360) % 360;
export const getFileRotations = (file) => fileRotations.get(file) || {};
export function setFileRotations(file, rotations) {
  if (file) fileRotations.set(file, { ...rotations });
}

// A preview modal owns its drafts. Switching files keeps them; closing the
// modal without saving drops them without changing the processing settings.
export function createOrientationDrafts() {
  const drafts = new Map();
  function isChanged(file, rotations) {
    const saved = getFileRotations(file);
    return [...new Set([...Object.keys(saved), ...Object.keys(rotations)])]
      .some((page) => (saved[page] || 0) !== (rotations[page] || 0));
  }
  return {
    read(file) { return { ...(drafts.get(file) || getFileRotations(file)) }; },
    update(file, rotations) { drafts.set(file, { ...rotations }); },
    hasChanges() { return [...drafts].some(([file, rotations]) => isChanged(file, rotations)); },
    save() {
      for (const [file, rotations] of drafts) setFileRotations(file, rotations);
      drafts.clear();
    }
  };
}

export function orientationDelta(width, height, rotation, orientation) {
  const sideways = normalizeRotation(rotation) % 180 !== 0;
  const displayedWidth = sideways ? height : width;
  const displayedHeight = sideways ? width : height;
  if (displayedWidth === displayedHeight) return rotation;
  const landscape = displayedWidth > displayedHeight;
  return landscape === (orientation === "landscape")
    ? rotation : normalizeRotation(rotation + 90);
}

export async function orientPdfFile(file, { force = false } = {}) {
  const rotations = { ...getFileRotations(file) };
  if (!force && !Object.values(rotations).some(Boolean)) return file;
  const formData = new FormData();
  formData.append("file", file);
  formData.append("rotations", JSON.stringify(rotations));
  const base = (import.meta.env?.VITE_API_BASE_URL || import.meta.env?.VITE_API_URL || "").replace(/\/$/, "");
  const response = await fetch(`${base}/api/pdf/change-orientation`, { method: "POST", body: formData });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === "string" ? error.detail : "Could not change page orientation.");
  }
  return new File([await response.blob()], file.name, { type: "application/pdf", lastModified: file.lastModified });
}
