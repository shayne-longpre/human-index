import type { Rgba } from './format';
/** Nominal colors carry no welfare ranking. Unknown/disputed values retain the neutral fill. */
export const conditionCategoryColors: Record<string, Rgba> = {
  P: [89, 153, 175, 255], A: [191, 160, 103, 255], IP: [121, 164, 148, 255], IA: [163, 145, 189, 255],
  'P~A': [207, 152, 111, 255], 'A~P': [186, 133, 159, 255],
};
