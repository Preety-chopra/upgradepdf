export function getTargetSizeBytes(value, unit) {
  const amount = Number(value);
  const multiplier = { KB: 1000, MB: 1000000 }[unit];
  const bytes = Math.floor(amount * multiplier);
  return Number.isFinite(amount) && amount > 0 && Number.isSafeInteger(bytes) && bytes > 0
    ? bytes
    : null;
}

export function getCompressionResult(job) {
  if (
    job?.operation !== "compress" ||
    job.status !== "completed" ||
    !Number.isFinite(job.input_size_bytes) ||
    !Number.isFinite(job.output_size_bytes) ||
    job.input_size_bytes <= 0 ||
    job.output_size_bytes < 0
  ) {
    return null;
  }

  const reduced = job.output_size_bytes < job.input_size_bytes;
  const percent = ((job.input_size_bytes - job.output_size_bytes) / job.input_size_bytes) * 100;
  const rounded = Number(percent.toFixed(1));
  const hasTarget = Number.isSafeInteger(job.target_size_bytes) && job.target_size_bytes > 0;
  const targetMet = hasTarget && job.output_size_bytes <= job.target_size_bytes;
  let title = reduced ? "Your compressed PDF is ready" : "PDF could not be reduced";
  let message = reduced
    ? "Your PDF file size has been reduced successfully."
    : "This PDF could not be made smaller at the selected level. Try a stronger compression level or keep your original file.";
  if (hasTarget) {
    title = targetMet ? "Your PDF meets the target size" : "Target size could not be reached";
    message = targetMet
      ? (reduced ? "Your PDF is at or below your requested size." : "Your PDF is already within your requested size. No reduction was needed.")
      : "The available compression settings could not reach your requested size while preserving the PDF content. You can download the smallest available file or try a larger target.";
  }

  return {
    reduced,
    title,
    message,
    canDownload: reduced || hasTarget,
    savings: reduced
      ? `${rounded === 0 ? "<0.1" : rounded}% space saved`
      : "No size reduction"
  };
}
