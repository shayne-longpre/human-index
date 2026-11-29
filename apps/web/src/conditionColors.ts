import type { Rgba } from './format';
export const boundsColor: Rgba = [173, 151, 212, 255];

/** Nominal colors carry no welfare ranking. Unknown/disputed values retain the neutral fill. */
export const conditionCategoryColors: Record<string, Rgba> = {
  P: [89, 153, 175, 255], A: [191, 160, 103, 255], IP: [121, 164, 148, 255], IA: [163, 145, 189, 255],
  'P~A': [207, 152, 111, 255], 'A~P': [186, 133, 159, 255],
};
const nominalPalette: Rgba[] = [[89,153,175,255],[191,160,103,255],[121,164,148,255],[163,145,189,255],[207,152,111,255],[186,133,159,255]];
export function conditionCategoryColor(code: string, labels: Record<string,string>): Rgba {
  if (['U','SU','unknown','suspected unknown','-66','-77','-88'].includes(code) || labels[code]?.startsWith('Not applicable')) return [148,151,151,255];
  const aliases: Record<string,string> = {present:'P',absent:'A','inferred present':'IP','inferred absent':'IA'};
  return conditionCategoryColors[aliases[code] ?? code] ?? nominalPalette[Math.max(0,Object.keys(labels).indexOf(code)) % nominalPalette.length];
}
