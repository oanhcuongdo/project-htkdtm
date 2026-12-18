import { ProductCategoryId } from './marketOverviewData';

export type SentimentLabel = 'positive' | 'neutral' | 'negative';

export interface CountrySentimentMetric {
  countryCode: string;
  totalReviews: number;
  avgRating: number; // 1 - 5
  positivePct: number;
  neutralPct: number;
  negativePct: number;
  ratingDistribution: { stars: number; pct: number }[];
}

export interface AspectSentimentItem {
  aspect: string;
  praiseCount: number;
  complaintCount: number;
  praiseExample: string;
  complaintExample: string;
}

export interface CustomerReviewSample {
  id: string;
  countryCode: string;
  categoryId: Exclude<ProductCategoryId, 'all'>;
  platform: 'Amazon' | 'Etsy';
  productName: string;
  rating: number;
  sentiment: SentimentLabel;
  confidencePct: number;
  aspectTags: string[];
  reviewDate: string;
  excerptVi: string;
  excerptOrig: string;
}

export interface NlpModelEvalMetric {
  modelName: string;
  datasetSplit: string;
  accuracyPct: number;
  macroF1Pct: number;
  precisionPct: number;
  recallPct: number;
  perClass: {
    label: string;
    precision: number;
    recall: number;
    f1: number;
    support: number;
  }[];
}
