import assert from 'node:assert/strict';
import test from 'node:test';
import { createOrientationDrafts, getFileRotations, setFileRotations, getOrientationDownloadFilename, normalizeRotation, orientationDelta, orientPdfFile } from '../src/utils/orientation.js';
import { getPageUrl, getSeoMetadata, getStructuredData } from '../src/seo.js';
import { getSeoContent } from '../src/data/seoContent.js';

test('page orientation uses displayed shape and wraps full rotations', () => {
  assert.equal(normalizeRotation(-90), 270);
  assert.equal(normalizeRotation(360), 0);
  assert.equal(orientationDelta(300, 500, 0, 'landscape'), 90);
  assert.equal(orientationDelta(300, 500, 90, 'landscape'), 90);
  assert.equal(orientationDelta(300, 500, 90, 'portrait'), 180);
  assert.equal(orientationDelta(500, 300, 0, 'portrait'), 90);
  assert.equal(orientationDelta(300, 300, 180, 'portrait'), 180);
});

test('orientation belongs to the file and original page, independent of merge order', () => {
  const first = new File(['first'], 'same-name.pdf');
  const second = new File(['second'], 'same-name.pdf');
  const edits = { 1: 90, 3: 180 };
  setFileRotations(first, edits);
  edits[1] = 270;
  const reordered = [second, first];
  assert.deepEqual(getFileRotations(reordered[0]), {});
  assert.deepEqual(getFileRotations(reordered[1]), { 1: 90, 3: 180 });
  setFileRotations(first, { 1: 0 });
  assert.deepEqual(getFileRotations(first), { 1: 0 });
});

test('preview edits stay pending until Save Changes commits all edited files', () => {
  const first = new File(['first'], 'same-name.pdf');
  const second = new File(['second'], 'same-name.pdf');
  const drafts = createOrientationDrafts();
  drafts.update(first, { 1: 90 });
  drafts.update(second, { 2: 270 });
  assert.equal(drafts.hasChanges(), true);
  assert.deepEqual(getFileRotations(first), {});
  assert.deepEqual(getFileRotations(second), {});
  // Return to the first file after switching the file selector.
  assert.deepEqual(drafts.read(first), { 1: 90 });
  drafts.save();
  assert.deepEqual(getFileRotations(first), { 1: 90 });
  assert.deepEqual(getFileRotations(second), { 2: 270 });
  assert.equal(drafts.hasChanges(), false);
  assert.deepEqual(createOrientationDrafts().read(first), { 1: 90 });
});

test('closing an unsaved preview retains the last saved orientation', () => {
  const file = new File(['source'], 'source.pdf');
  setFileRotations(file, { 1: 90 });
  const closedPreview = createOrientationDrafts();
  closedPreview.update(file, { 1: 180, 2: 270 });
  const reopenedPreview = createOrientationDrafts();
  assert.deepEqual(reopenedPreview.read(file), { 1: 90 });
  assert.equal(reopenedPreview.hasChanges(), false);
});

test('restoring the saved orientation removes the unsaved change indicator', () => {
  const file = new File(['source'], 'source.pdf');
  const drafts = createOrientationDrafts();
  drafts.update(file, { 1: 90 });
  assert.equal(drafts.hasChanges(), true);
  drafts.update(file, { 1: 0 });
  assert.equal(drafts.hasChanges(), false);
  setFileRotations(file, { 1: 90 });
  drafts.update(file, { 1: 0 });
  assert.equal(drafts.hasChanges(), true);
});

test('unchanged files skip orientation requests; edited files submit every page delta', async () => {
  const originalFetch = globalThis.fetch;
  const first = new File(['%PDF-test'], 'first.pdf', {type:'application/pdf'});
  assert.equal(await orientPdfFile(first), first);
  setFileRotations(first, { 1: 90, 2: 270 });
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    return new Response(new Blob(['oriented']), {status:200});
  };
  try {
    const output = await orientPdfFile(first);
    assert.equal(calls[0].url, '/api/pdf/change-orientation');
    assert.deepEqual(JSON.parse(calls[0].options.body.get('rotations')), { 1: 90, 2: 270 });
    assert.equal(output.name, 'first.pdf');
    assert.equal(getOrientationDownloadFilename(output.name), 'first-orientation-changed.pdf');
    assert.equal(output.type, 'application/pdf');
    assert.equal(await output.text(), 'oriented');
    // Uploading again starts from the original, avoiding cumulative rotations.
    await orientPdfFile(first);
    assert.equal(await calls[1].options.body.get('file').text(), '%PDF-test');
    globalThis.fetch = async () => new Response(JSON.stringify({detail:'Invalid page'}), {status:422});
    await assert.rejects(orientPdfFile(first), /Invalid page/);
  } finally { globalThis.fetch = originalFetch; }
});

test('standalone orientation has unique canonical metadata, schema and visible guidance', () => {
  const route = {name:'pdf-tool', params:{tool:'change-orientation'}, query:{}};
  assert.equal(getPageUrl(route), 'https://upgradepdf.com/tools/change-orientation');
  assert.match(getSeoMetadata(route).title, /Change PDF Orientation/);
  assert.match(getSeoMetadata(route).description, /portrait or landscape/);
  const graph = getStructuredData(route)['@graph'];
  assert.ok(graph.some(item => item['@type'] === 'WebPage'));
  assert.ok(graph.some(item => item['@type'] === 'BreadcrumbList'));
  assert.equal(graph.find(item => item['@type'] === 'WebApplication').offers.price, '0');
  assert.match(getSeoContent('change-orientation').heading, /Orientation/);
});
