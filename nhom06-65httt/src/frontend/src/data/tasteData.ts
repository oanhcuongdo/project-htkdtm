import { ProductCategoryId } from './marketOverviewData';

export type CeramicPlatform = 'all' | 'Etsy' | 'Amazon';

export interface TasteAttributeScore {
  name: string;
  sharePct: number;
  growthPct: number;
  swatch?: string;
}

export interface CountryTasteProfile {
  countryCode: string;
  platformBias: { Etsy: number; Amazon: number };
  avgPriceUsd: number;
  topProductTypes: { name: string; sharePct: number; growthPct: number }[];
  colors: TasteAttributeScore[];
  shapes: TasteAttributeScore[];
  materials: TasteAttributeScore[];
  styles: TasteAttributeScore[];
  priceRanges: { label: string; sharePct: number }[];
  summaryNote: string;
}

export interface TrendingTasteCombo {
  id: string;
  countryCode: string;
  categoryId: Exclude<ProductCategoryId, 'all'>;
  productType: string;
  color: string;
  colorSwatch: string;
  shape: string;
  material: string;
  style: string;
  avgPriceUsd: number;
  demandGrowthPct: number;
  searchScore: number;
  status: 'rising' | 'steady' | 'cooling';
}
