import { describe, it, expect } from 'vitest';
import { localizedPath } from './data';
import { base64Bytes } from './api';
describe('Bilingual indexing', () => {
 it('uses English at / by default', () => expect(localizedPath('en')).toBe('/'));
 it('keeps French at a distinct indexable URL', () => expect(localizedPath('fr')).toBe('/fr'));
 it('localizes the About page without losing its English URL', () => { expect(localizedPath('en', '/about')).toBe('/about'); expect(localizedPath('fr', '/about')).toBe('/fr/a-propos'); });
 it('retains distinct translated guide URLs', () => { expect(localizedPath('en', '/configs/ha-tunnel-plus')).toBe('/configs/ha-tunnel-plus'); expect(localizedPath('fr', '/configs/ha-tunnel-plus')).toBe('/fr/configs/ha-tunnel-plus'); });
});
describe('Binary files', () => { it('preserves bytes including zero and high values', () => expect([...base64Bytes('AAH/gA==')]).toEqual([0, 1, 255, 128])); });
