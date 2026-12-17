import { orientPdfFile } from "../utils/orientation";
import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "";

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000
});

export function buildAbsoluteUrl(relativeUrl) {
  if (!relativeUrl) {
    return null;
  }

  if (relativeUrl.startsWith("http://") || relativeUrl.startsWith("https://")) {
    return relativeUrl;
  }

  return `${API_BASE_URL}${relativeUrl}`;
}

export async function getJob(jobId) {
  const response = await apiClient.get(`/api/jobs/${jobId}`);
  return response.data;
}

export async function submitMerge(files, onUploadProgress) {
  const formData = new FormData();

  for (const file of files) formData.append("files", await orientPdfFile(file));

  const response = await apiClient.post("/api/pdf/merge", formData, {
    headers: {
      "Content-Type": "multipart/form-data"
    },
    onUploadProgress
  });

  return response.data;
}

export async function submitCompare(referenceFile, revisedFile, onUploadProgress) {
  referenceFile = await orientPdfFile(referenceFile);
  revisedFile = await orientPdfFile(revisedFile);
  const formData = new FormData();
  formData.append("files", referenceFile);
  formData.append("files", revisedFile);

  const response = await apiClient.post("/api/pdf/compare", formData, {
    headers: {
      "Content-Type": "multipart/form-data"
    },
    onUploadProgress
  });

  return response.data;
}

export async function submitCompress(file, quality, onUploadProgress, targetSizeBytes = null) {
  const formData = new FormData();

  formData.append("file", await orientPdfFile(file));
  formData.append("quality", quality);
  if (targetSizeBytes !== null) {
    formData.append("target_size_bytes", targetSizeBytes);
  }

  const response = await apiClient.post("/api/pdf/compress", formData, {
    headers: {
      "Content-Type": "multipart/form-data"
    },
    onUploadProgress
  });

  return response.data;
}

export async function submitOptimize(file, options, onUploadProgress) {
  const formData = new FormData();

  formData.append("file", await orientPdfFile(file));
  options.forEach((option) => formData.append("options", option));

  const response = await apiClient.post("/api/pdf/optimize", formData, {
    headers: {
      "Content-Type": "multipart/form-data"
    },
    onUploadProgress
  });

  return response.data;
}

export async function submitSplit(file, pages, onUploadProgress) {
  const formData = new FormData();

  formData.append("file", await orientPdfFile(file));
  formData.append("pages", pages);

  const response = await apiClient.post("/api/pdf/split", formData, {
    headers: {
      "Content-Type": "multipart/form-data"
    },
    onUploadProgress
  });

  return response.data;
}

export async function submitRotate(file, pages, angle, onUploadProgress) {
  const formData = new FormData();

  formData.append("file", await orientPdfFile(file));
  formData.append("pages", pages);
  formData.append("angle", angle);

  const response = await apiClient.post("/api/pdf/rotate", formData, {
    headers: {
      "Content-Type": "multipart/form-data"
    },
    onUploadProgress
  });

  return response.data;
}

export async function submitDeletePages(file, pages, onUploadProgress) {
  const formData = new FormData();

  formData.append("file", await orientPdfFile(file));
  formData.append("pages", pages);

  const response = await apiClient.post("/api/pdf/delete-pages", formData, {
    headers: {
      "Content-Type": "multipart/form-data"
    },
    onUploadProgress
  });

  return response.data;
}

export async function submitReorderPages(file, pageOrder, onUploadProgress) {
  const formData = new FormData();

  formData.append("file", await orientPdfFile(file));
  formData.append("page_order", pageOrder.join(","));

  const response = await apiClient.post("/api/pdf/reorder-pages", formData, {
    headers: {
      "Content-Type": "multipart/form-data"
    },
    onUploadProgress
  });

  return response.data;
}
