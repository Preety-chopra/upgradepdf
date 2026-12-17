<template>
  <div class="orientation-controls" role="group" :aria-label="`Orientation of page ${pageNumber}`">
    <span>Page {{ pageNumber }} orientation</span>
    <button type="button" :disabled="disabled" :aria-label="`Rotate page ${pageNumber} left 90 degrees`" @click="rotate(-90)">↶ Left</button>
    <button type="button" :disabled="disabled" :aria-label="`Rotate page ${pageNumber} right 90 degrees`" @click="rotate(90)">↷ Right</button>
    <button type="button" :disabled="disabled" @click="setOrientation('portrait')">Portrait</button>
    <button type="button" :disabled="disabled" @click="setOrientation('landscape')">Landscape</button>
    <button type="button" :disabled="disabled || !rotation" @click="$emit('change', 0)">Reset page</button>
    <small aria-live="polite">{{ rotation ? `${rotation}° clockwise from original` : 'Original orientation' }}</small>
  </div>
</template>

<script setup>
import { normalizeRotation, orientationDelta } from "../utils/orientation";
const props = defineProps({
  pageNumber: { type: Number, required: true },
  rotation: { type: Number, default: 0 },
  width: { type: Number, default: 0 },
  height: { type: Number, default: 0 },
  disabled: Boolean
});
const emit = defineEmits(["change"]);
function rotate(angle) { emit("change", normalizeRotation(props.rotation + angle)); }
function setOrientation(value) {
  emit("change", orientationDelta(props.width, props.height, props.rotation, value));
}
</script>
