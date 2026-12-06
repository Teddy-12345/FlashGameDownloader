// 直接采用 Teddy-personal 图标库 SVG，并沿用 WebTV 的光学视框。
import download from './icons/download.svg?raw';
import upload from './icons/upload.svg?raw';
import folder from './icons/folder.svg?raw';
import close from './icons/close.svg?raw';
import search from './icons/search.svg?raw';
import plus from './icons/plus.svg?raw';
import save from './icons/save.svg?raw';
const sources: Record<string, string> = { download, upload, folder, close, search, save, plus };
export function icon(name: string): string {
  const source = sources[name];
  if (!source) return '';
  return source.replace(/<svg\b([^>]*)>/, (_, attributes: string) => {
    const attrs = attributes.replace(/\s(?:width|height)="[^"]*"/g, '').replace('viewBox="0 0 192 192"', 'viewBox="24 24 144 144"');
    return `<svg ${attrs} class="asset-icon" data-icon="${name}" aria-hidden="true" focusable="false"${attrs.includes('fill=') ? '' : ' fill="currentColor"'}>`;
  });
}
