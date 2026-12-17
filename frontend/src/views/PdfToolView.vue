<template>
  <section class="tool-page">
    <RouterLink to="/" class="back-link">← Back to tools</RouterLink>

    <div class="tool-layout">
      <div class="tool-panel">
        <p class="eyebrow">PDF tool</p>
        <h1>{{ config.title }}</h1>
        <p class="tool-description">
          {{ config.description }}
        </p>

        <div class="privacy-note">
          Your files are processed in a secure, isolated environment and deleted
          automatically.
        </div>

        <FileDropzone
          :key="tool"
          ref="fileDropzone"
          :multiple="config.multiple"
          @files-selected="handleFilesSelected"
          @files-reordered="handleFilesReordered"
        />

        <div v-if="tool === 'split' || tool === 'delete-pages'" class="form-group">
          <label for="pages">Pages</label>
          <input
            id="pages"
            v-model="pages"
            type="text"
            placeholder="Example: 1-3 or 1,4,6"
          />
          <small>
            You can type pages manually or select pages from the preview.
          </small>
        </div>

        <div v-if="tool === 'rotate'" class="form-group">
          <label for="rotate-pages">Pages</label>
          <input
            id="rotate-pages"
            v-model="pages"
            type="text"
            placeholder="all or 1,3,5"
          />
          <small>
            Use "all", type selected pages manually, or select pages from the preview.
          </small>
        </div>

        <div v-if="tool === 'rotate'" class="form-group">
          <label for="angle">Rotation angle</label>
          <select id="angle" v-model="angle">
            <option value="90">90 degrees</option>
            <option value="180">180 degrees</option>
            <option value="270">270 degrees</option>
            <option value="-90">-90 degrees</option>
          </select>
        </div>

        <fieldset v-if="tool === 'compress'" class="compression-options">
          <legend>Compression method</legend>
          <label class="compression-option" :class="{ selected: compressionMode === 'level' }">
            <input v-model="compressionMode" name="compression-method" type="radio" value="level" />
            <span><strong>Choose a compression level</strong></span>
          </label>
          <label class="compression-option" :class="{ selected: compressionMode === 'target' }">
            <input v-model="compressionMode" name="compression-method" type="radio" value="target" />
            <span><strong>Set a target file size</strong></span>
          </label>
        </fieldset>

        <div v-if="tool === 'compress' && compressionMode === 'target'" class="form-group">
          <label for="target-size">Desired maximum file size</label>
          <div class="target-size-inputs">
            <input
              id="target-size"
              v-model="targetSize"
              type="number"
              :min="targetSizeUnit === 'KB' ? 0.001 : 0.000001"
              step="any"
              placeholder="Example: 500"
              aria-describedby="target-size-help target-size-error"
              :aria-invalid="targetSize !== '' && targetSizeBytes === null"
            />
            <select id="target-size-unit" v-model="targetSizeUnit" aria-label="Target size unit">
              <option value="KB">KB</option>
              <option value="MB">MB</option>
            </select>
          </div>
          <small id="target-size-help">
            We’ll aim for this size or smaller. Smaller targets may reduce image quality.
            If the target cannot be reached, you can download the smallest available file.
            1 MB = 1,000 KB.
          </small>
          <small id="target-size-error" class="option-warning" role="status">
            {{ targetSize !== '' && targetSizeBytes === null ? "Enter a valid positive size in KB or MB." : "" }}
          </small>
        </div>

        <fieldset v-if="tool === 'compress' && compressionMode === 'level'" class="compression-options">
          <legend>Compression level</legend>

          <label
            v-for="option in compressionOptions"
            :key="option.value"
            class="compression-option"
            :class="{ selected: quality === option.value }"
          >
            <input v-model="quality" type="radio" :value="option.value" />
            <span>
              <strong>{{ option.label }}</strong>
              <small>{{ option.description }}</small>
            </span>
          </label>
        </fieldset>

        <fieldset v-if="tool === 'optimize'" class="optimization-options">
          <legend>Optimization tasks</legend>
          <p class="field-help">
            Select one or more scan improvements. Options are applied from cleanup to text enhancement.
          </p>

          <label
            v-for="option in optimizationOptions"
            :key="option.value"
            class="optimization-option"
            :class="{ selected: selectedOptimizations.includes(option.value) }"
          >
            <input v-model="selectedOptimizations" type="checkbox" :value="option.value" />
            <span>
              <strong>{{ option.label }}</strong>
              <small>{{ option.description }}</small>
            </span>
          </label>

          <p v-if="!selectedOptimizations.length" class="option-warning" role="alert">
            Select at least one optimization task.
          </p>
        </fieldset>

        <PdfPageOrganizer
          v-if="tool === 'reorder-pages' && previewFile"
          :file="previewFile"
          @order-change="handlePageOrderChange"
          @page-count="handlePageCount"
          @preview-error="handleOrganizerError"
        />

        <PdfPreview v-if="tool === 'change-orientation' && previewFile" :file="previewFile" @page-count="handlePageCount" />

        <div v-if="files.length" class="selected-file-actions">
          <button
            v-if="!['reorder-pages', 'change-orientation'].includes(tool)"
            type="button"
            class="secondary-btn"
            @click="openPreview"
          >
            View uploaded PDF
          </button>
          <small v-if="tool !== 'change-orientation'" class="orientation-help">Change individual page orientations in the preview.</small>
          <button
            type="button"
            class="primary-btn"
            :disabled="isSubmitDisabled"
            @click="submitTool"
          >
            {{ isSubmitting ? "Uploading..." : config.buttonText }}
          </button>
          <button type="button" class="danger-btn" @click="clearSelectedFiles">
            Delete {{ files.length > 1 ? "PDFs" : "PDF" }}
          </button>
        </div>

        <p v-if="previewSaveMessage" class="orientation-help" role="status">{{ previewSaveMessage }}</p>

        <div v-if="pageCount" class="page-count-note">
          Detected {{ pageCount }} page{{ pageCount > 1 ? "s" : "" }} in this PDF.
        </div>

        <div v-if="uploadProgress > 0 && uploadProgress < 100" class="progress-wrap">
          <div class="progress-label">
            <span>Uploading</span>
            <span>{{ uploadProgress }}%</span>
          </div>
          <div class="progress-track">
            <div class="progress-bar" :style="{ width: `${uploadProgress}%` }"></div>
          </div>
        </div>

        <div
          v-if="job && ['pending', 'processing'].includes(job.status)"
          class="compact-job-status"
          role="status"
          aria-live="polite"
        >
          <span class="preview-spinner" aria-hidden="true"></span>
          <span>
            <strong>{{ job.status === "pending" ? "Waiting to start" : "Processing your PDF" }}</strong>
            <small>You can keep this page open. Your download will appear automatically.</small>
          </span>
        </div>

        <div v-if="job?.status === 'completed'" class="completed-download-bar" role="status">
          <div>
            <strong>{{ compressionResult?.title || "Your PDF is ready" }}</strong>
            <small>{{ job.output_filename }}</small>
          </div>
          <button type="button" class="primary-btn" @click="isResultModalOpen = true">
            {{ compressionResult?.reduced === false ? "View result" : "Download PDF" }}
          </button>
        </div>

        <p v-if="job?.status === 'failed'" class="error-box">
          {{ job.error_message || "Processing failed. Please try again." }}
        </p>

        <p v-if="errorMessage" class="error-box">
          {{ errorMessage }}
        </p>
      </div>
    </div>
  </section>

  <SeoContentSection />

  <Teleport to="body">
    <div
      v-if="showPreview"
      class="preview-modal-backdrop"
      role="presentation"
      @click.self="isPreviewOpen = false"
    >
      <section
        class="preview-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="preview-modal-title"
      >
        <header class="preview-modal-header">
          <div>
            <p class="eyebrow">Uploaded PDF preview</p>
            <h2 id="preview-modal-title">{{ previewFile?.name }}</h2>
          </div>
          <button
            type="button"
            class="download-modal-close"
            aria-label="Close PDF preview"
            @click="isPreviewOpen = false"
          >
            &times;
          </button>
        </header>

        <div v-if="files.length > 1" class="preview-modal-file-selector">
          <label for="preview-file">Select file to preview</label>
          <select id="preview-file" v-model.number="activePreviewIndex">
            <option
              v-for="(file, index) in files"
              :key="`${file.name}-${file.size}-${index}`"
              :value="index"
            >
              {{ index + 1 }}. {{ file.name }}
            </option>
          </select>
          <small>
            File {{ activePreviewIndex + 1 }} of {{ files.length }}. Processing still uses
            every selected file in the displayed order.
          </small>
        </div>

        <div class="preview-modal-body">
          <PdfPreview
            ref="previewEditor"
            :file="previewFile"
            :selectable="isPageSelectionTool"
            require-save
            v-model="selectedPagesFromPreview"
            @page-count="handlePageCount"
            @orientation-dirty="previewHasChanges = $event"
            @orientation-saved="handlePreviewSaved"
          />
        </div>
        <footer class="preview-modal-footer">
          <p role="status">{{ previewHasChanges ? 'Unsaved orientation changes. Save applies edits to all files changed in this preview.' : 'No unsaved orientation changes.' }}</p>
          <button type="button" class="secondary-btn" @click="isPreviewOpen = false">Close preview</button>
          <button
            type="button"
            class="primary-btn"
            :disabled="!previewHasChanges"
            @click="previewEditor?.saveOrientationChanges()"
          >Save Changes</button>
        </footer>
      </section>
    </div>
  </Teleport>

  <Teleport to="body">
    <div
      v-if="isResultModalOpen && downloadUrl"
      class="download-modal-backdrop"
      role="presentation"
      @click.self="isResultModalOpen = false"
    >
      <section
        class="download-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="download-modal-title"
      >
        <button
          type="button"
          class="download-modal-close"
          aria-label="Close download dialog"
          @click="isResultModalOpen = false"
        >
          &times;
        </button>

        <div
          class="download-modal-icon"
          :class="{ 'no-reduction': compressionResult?.reduced === false }"
          aria-hidden="true"
        >{{ compressionResult?.reduced === false ? "!" : "\u2713" }}</div>
        <p class="eyebrow">Processing complete</p>
        <h2 id="download-modal-title">{{ compressionResult?.title || "Your PDF is ready" }}</h2>
        <p>{{ compressionResult?.message || "Your processed file has been created successfully." }}</p>

        <div
          v-if="job?.operation === 'compress'"
          class="compression-summary"
        >
          <dl class="compression-size-comparison">
            <div v-if="job.target_size_bytes">
              <dt>Target maximum</dt>
              <dd>{{ formatSize(job.target_size_bytes) }}</dd>
            </div>
            <div>
              <dt>Before compression</dt>
              <dd>{{ formatSize(job.input_size_bytes) }}</dd>
            </div>
            <div>
              <dt>After compression</dt>
              <dd>{{ formatSize(job.output_size_bytes) }}</dd>
            </div>
          </dl>
          <span
            v-if="compressionResult"
            class="compression-savings"
            :class="{ 'no-reduction': !compressionResult.reduced }"
          >
            {{ compressionResult.savings }}
          </span>
        </div>

        <a
          v-if="!compressionResult || compressionResult.canDownload"
          class="primary-btn full-width"
          :href="downloadUrl"
          :download="job?.output_filename || 'processed.pdf'"
          @click="isResultModalOpen = false"
        >
          Download {{ job?.output_filename || "processed PDF" }}
        </a>
      </section>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import FileDropzone from "../components/FileDropzone.vue";
import PdfPageOrganizer from "../components/PdfPageOrganizer.vue";
import PdfPreview from "../components/PdfPreview.vue";
import SeoContentSection from "../components/SeoContentSection.vue";
import { getCompressionResult, getTargetSizeBytes } from "../utils/compression";
import { getOrientationDownloadFilename, orientPdfFile } from "../utils/orientation";
import {
  buildAbsoluteUrl,
  getJob,
  submitCompress,
  submitDeletePages,
  submitMerge,
  submitOptimize,
  submitReorderPages,
  submitRotate,
  submitSplit
} from "../services/api";

const route = useRoute();
const router = useRouter();

const files = ref([]);
const pages = ref("");
const selectedPagesFromPreview = ref("");
const angle = ref("90");
const quality = ref("balanced");
const compressionMode = ref("level");
const targetSize = ref("");
const targetSizeUnit = ref("KB");
const targetSizeBytes = computed(() => getTargetSizeBytes(targetSize.value, targetSizeUnit.value));
const selectedOptimizations = ref(["deskew", "whiten_background", "darken_text"]);
const isSubmitting = ref(false);
const uploadProgress = ref(0);
const errorMessage = ref("");
const job = ref(null);
const pollingTimer = ref(null);
const pageCount = ref(0);
const activePreviewIndex = ref(0);
const pageOrder = ref([]);
const organizerError = ref("");
const isResultModalOpen = ref(false);
const isPreviewOpen = ref(false);
const previewEditor = ref(null);
const previewHasChanges = ref(false);
const previewSaveMessage = ref("");
const fileDropzone = ref(null);
const orientationDownloadUrl = ref("");

const tool = computed(() => route.params.tool);

const toolConfigs = {
  "change-orientation": {
    title: "Change PDF Page Orientation",
    description: "Set each PDF page to portrait or landscape, or rotate it left or right. Preview your changes and download the corrected PDF.",
    multiple: false,
    buttonText: "Save Page Orientations"
  },
  compress: {
    title: "Compress PDF",
    description:
      "Reduce PDF file size while preserving text, links, forms, and page layout.",
    multiple: false,
    buttonText: "Compress PDF"
  },
  optimize: {
    title: "Optimize PDF",
    description:
      "Clean scanned pages, correct skew, improve contrast, and make recognized text searchable.",
    multiple: false,
    buttonText: "Optimize PDF"
  },
  merge: {
    title: "Merge PDF",
    description: "Combine two or more PDF files into a single PDF document.",
    multiple: true,
    buttonText: "Merge PDF"
  },
  split: {
    title: "Split PDF",
    description: "Extract selected pages and save them as a new PDF.",
    multiple: false,
    buttonText: "Split PDF"
  },
  rotate: {
    title: "Rotate PDF",
    description: "Rotate all pages or selected pages by a chosen angle.",
    multiple: false,
    buttonText: "Rotate PDF"
  },
  "delete-pages": {
    title: "Delete Pages",
    description: "Remove selected pages and download the remaining PDF.",
    multiple: false,
    buttonText: "Delete Pages"
  },
  "reorder-pages": {
    title: "Reorder PDF Pages",
    description: "Arrange PDF pages visually, then export a new document in your chosen order.",
    multiple: false,
    buttonText: "Export Reordered PDF"
  }
};

const compressionOptions = [
  {
    value: "light",
    label: "Light",
    description: "Best visual quality with a smaller size reduction."
  },
  {
    value: "balanced",
    label: "Balanced",
    description: "Recommended for sharing, email, and everyday use."
  },
  {
    value: "strong",
    label: "Strong",
    description: "Smallest files with more image quality reduction."
  }
];

const optimizationOptions = [
  {
    value: "vectorize_text",
    label: "Recognize and vectorize text",
    description: "Add a searchable, selectable OCR text layer to scanned pages."
  },
  {
    value: "invert_colors",
    label: "Invert colors",
    description: "Swap light and dark colors, including black and white."
  },
  {
    value: "deskew",
    label: "Align scanned text automatically",
    description: "Straighten pages that were scanned at a slight angle."
  },
  {
    value: "whiten_background",
    label: "Optimize background",
    description: "Turn light shades and yellowish paper closer to white."
  },
  {
    value: "darken_text",
    label: "Darken text",
    description: "Turn dark text tones black to improve readability."
  },
  {
    value: "enhance_font_weight",
    label: "Enhance font weight",
    description: "Thicken faint or thin strokes for clearer text."
  }
];

const config = computed(() => {
  return toolConfigs[tool.value] || toolConfigs.merge;
});

const previewFile = computed(() => {
  if (!files.value.length) {
    return null;
  }

  return files.value[activePreviewIndex.value] || files.value[0];
});

const showPreview = computed(() => {
  return isPreviewOpen.value && Boolean(previewFile.value);
});

const downloadUrl = computed(() => orientationDownloadUrl.value || buildAbsoluteUrl(job.value?.download_url));
const compressionResult = computed(() => getCompressionResult(job.value));

const isPageSelectionTool = computed(() => {
  return ["split", "rotate", "delete-pages"].includes(tool.value);
});

const isSubmitDisabled = computed(() => {
  if (isSubmitting.value) {
    return true;
  }

  if (tool.value === "merge") {
    return files.value.length < 2;
  }

  if (["split", "delete-pages"].includes(tool.value)) {
    return files.value.length < 1 || !pages.value.trim();
  }

  if (tool.value === "rotate") {
    return files.value.length < 1 || !pages.value.trim() || !angle.value;
  }

  if (tool.value === "compress") {
    return files.value.length < 1 || (compressionMode.value === "target" ? targetSizeBytes.value === null : !quality.value);
  }

  if (tool.value === "optimize") {
    return files.value.length < 1 || selectedOptimizations.value.length < 1;
  }

  if (tool.value === "reorder-pages") {
    return files.value.length < 1 || pageOrder.value.length < 1 || Boolean(organizerError.value);
  }

  if (tool.value === "change-orientation") return files.value.length < 1 || pageCount.value < 1;

  return true;
});

watch(
  () => route.params.tool,
  (newTool) => {
    if (!toolConfigs[newTool]) {
      router.replace("/");
      return;
    }

    resetStateForTool(newTool);
  },
  { immediate: true }
);

watch(selectedPagesFromPreview, (value) => {
  if (!value) {
    return;
  }

  pages.value = value;
});

watch(
  () => job.value?.status,
  (status) => {
    if (status === "completed") {
      isResultModalOpen.value = true;
    }
  }
);

onMounted(() => {
  window.addEventListener("keydown", handleModalKeydown);
});

onBeforeUnmount(() => {
  clearOrientationDownload();
  stopPolling();
  window.removeEventListener("keydown", handleModalKeydown);
});

function resetStateForTool(newTool) {
  previewSaveMessage.value = "";
  clearOrientationDownload();
  files.value = [];
  job.value = null;
  errorMessage.value = "";
  uploadProgress.value = 0;
  angle.value = "90";
  quality.value = "balanced";
  compressionMode.value = "level";
  targetSize.value = "";
  targetSizeUnit.value = "KB";
  selectedOptimizations.value = ["deskew", "whiten_background", "darken_text"];
  selectedPagesFromPreview.value = "";
  pageCount.value = 0;
  activePreviewIndex.value = 0;
  pageOrder.value = [];
  organizerError.value = "";
  isResultModalOpen.value = false;
  isPreviewOpen.value = false;
  pages.value = newTool === "rotate" ? "all" : "";
  stopPolling();
}

function handleFilesSelected(selectedFiles) {
  previewSaveMessage.value = "";
  clearOrientationDownload();
  files.value = selectedFiles;
  errorMessage.value = "";
  job.value = null;
  selectedPagesFromPreview.value = "";
  pageCount.value = 0;
  activePreviewIndex.value = 0;
  pageOrder.value = [];
  organizerError.value = "";
  isResultModalOpen.value = false;
  isPreviewOpen.value = false;

  if (tool.value === "rotate") {
    pages.value = "all";
  } else {
    pages.value = "";
  }
}

function handleFilesReordered(reorderedFiles) {
  const activeFile = previewFile.value;
  files.value = reorderedFiles;

  const reorderedPreviewIndex = reorderedFiles.indexOf(activeFile);
  activePreviewIndex.value = reorderedPreviewIndex >= 0 ? reorderedPreviewIndex : 0;
}

function handlePageCount(count) {
  pageCount.value = count;
}

function openPreview() {
  previewHasChanges.value = false;
  previewSaveMessage.value = "";
  isPreviewOpen.value = true;
}

function handlePreviewSaved() {
  previewSaveMessage.value = "Orientation changes saved. They will be included when you process your PDFs.";
  isPreviewOpen.value = false;
}

function clearSelectedFiles() {
  fileDropzone.value?.clearFiles();
}

function handlePageOrderChange(order) {
  pageOrder.value = order;
}

function handleOrganizerError(message) {
  organizerError.value = message;
}

function handleUploadProgress(progressEvent) {
  if (!progressEvent.total) {
    return;
  }

  uploadProgress.value = Math.round(
    (progressEvent.loaded * 100) / progressEvent.total
  );
}

function formatSize(bytes) {
  if (bytes == null) {
    return "Unavailable";
  }

  if (bytes < 1000) {
    return `${bytes} B`;
  }

  if (bytes < 1000000) {
    return `${(bytes / 1000).toFixed(1)} KB`;
  }

  return `${(bytes / 1000000).toFixed(2)} MB`;
}

async function submitTool() {
  errorMessage.value = "";
  isSubmitting.value = true;
  uploadProgress.value = 0;
  job.value = null;
  isResultModalOpen.value = false;

  try {
    if (tool.value === "change-orientation") {
      const result = await orientPdfFile(files.value[0], { force: true });
      clearOrientationDownload();
      orientationDownloadUrl.value = URL.createObjectURL(result);
      job.value = { status: "completed", output_filename: getOrientationDownloadFilename(files.value[0].name) };
      return;
    }
    let response;

    if (tool.value === "merge") {
      response = await submitMerge(files.value, handleUploadProgress);
    }

    if (tool.value === "compress") {
      response = await submitCompress(
        files.value[0],
        quality.value,
        handleUploadProgress,
        compressionMode.value === "target" ? targetSizeBytes.value : null
      );
    }

    if (tool.value === "optimize") {
      response = await submitOptimize(
        files.value[0],
        selectedOptimizations.value,
        handleUploadProgress
      );
    }

    if (tool.value === "split") {
      response = await submitSplit(files.value[0], pages.value, handleUploadProgress);
    }

    if (tool.value === "rotate") {
      response = await submitRotate(
        files.value[0],
        pages.value || "all",
        Number(angle.value),
        handleUploadProgress
      );
    }

    if (tool.value === "delete-pages") {
      response = await submitDeletePages(
        files.value[0],
        pages.value,
        handleUploadProgress
      );
    }

    if (tool.value === "reorder-pages") {
      response = await submitReorderPages(
        files.value[0],
        pageOrder.value,
        handleUploadProgress
      );
    }

    uploadProgress.value = 100;

    if (!response?.job_id) {
      throw new Error("Job ID not received from server.");
    }

    await loadJob(response.job_id);
    startPolling(response.job_id);
  } catch (error) {
    errorMessage.value =
      error?.response?.data?.detail ||
      error?.message ||
      "Something went wrong while processing your PDF.";
  } finally {
    isSubmitting.value = false;
  }
}

function clearOrientationDownload() {
  if (orientationDownloadUrl.value) URL.revokeObjectURL(orientationDownloadUrl.value);
  orientationDownloadUrl.value = "";
}

async function loadJob(jobId) {
  job.value = await getJob(jobId);
}

function startPolling(jobId) {
  stopPolling();

  pollingTimer.value = window.setInterval(async () => {
    try {
      await loadJob(jobId);

      if (["completed", "failed", "purged"].includes(job.value?.status)) {
        stopPolling();
      }
    } catch (error) {
      stopPolling();
      errorMessage.value = "Could not refresh job status.";
    }
  }, 2000);
}

function stopPolling() {
  if (pollingTimer.value) {
    window.clearInterval(pollingTimer.value);
    pollingTimer.value = null;
  }
}

function handleModalKeydown(event) {
  if (event.key === "Escape") {
    isResultModalOpen.value = false;
    isPreviewOpen.value = false;
  }
}
</script>
