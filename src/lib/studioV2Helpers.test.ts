import test from 'node:test';
import assert from 'node:assert/strict';
import {
  DIRECTOR_STAGE_LIST,
  TEMPLATE_SCENE_SPECS,
  YOUNG_MASTER_STYLES,
  computeDirectorCompletionPercent,
  convertMetersToUnit,
  formatStorageBytes,
  getArchitectureLightingPalette,
  isArchFloorVisible,
  resolveSafeRigClip,
} from './studioV2Helpers';

test('DIRECTOR_STAGE_LIST exposes all 14 stages and calculates completion percent accurately', () => {
  assert.equal(DIRECTOR_STAGE_LIST.length, 14);
  assert.equal(computeDirectorCompletionPercent([]), 0);
  assert.equal(computeDirectorCompletionPercent(['audience_analysis', 'research', 'research']), 14);
  assert.equal(computeDirectorCompletionPercent([...DIRECTOR_STAGE_LIST]), 100);
});

test('YOUNG_MASTER_STYLES covers 5 styles and resolveSafeRigClip falls back safely on invalid clip', () => {
  assert.equal(YOUNG_MASTER_STYLES.length, 5);
  assert.deepEqual(resolveSafeRigClip('point_visual_right'), {
    clip: 'point_visual_right',
    fellBack: false,
  });
  assert.deepEqual(resolveSafeRigClip('backflip_invalid'), {
    clip: 'idle_breathing',
    fellBack: true,
  });
});

test('Architecture helpers convert meters/feet, provide lighting presets, and filter cutaway floors', () => {
  assert.equal(convertMetersToUnit(10, 'm'), '10.00 m');
  assert.equal(convertMetersToUnit(10, 'ft'), '32.81 ft');
  assert.equal(getArchitectureLightingPalette('night').skyHex, '#060B16');
  assert.equal(getArchitectureLightingPalette('sunset').sunHex, '#FB923C');
  assert.equal(isArchFloorVisible(4, 3, true), false);
  assert.equal(isArchFloorVisible(2, 3, true), true);
});

test('TEMPLATE_SCENE_SPECS defines all 10 3D templates and formatStorageBytes formats KB/MB', () => {
  assert.equal(Object.keys(TEMPLATE_SCENE_SPECS).length, 10);
  assert.equal(formatStorageBytes(0), '0 KB');
  assert.equal(formatStorageBytes(5120), '5 KB');
  assert.equal(formatStorageBytes(2 * 1024 * 1024), '2.00 MB');
});
