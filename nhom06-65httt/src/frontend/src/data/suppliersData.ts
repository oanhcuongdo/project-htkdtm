import { ProductCategoryId } from './marketOverviewData';

export interface DomesticSupplier {
  id: string;
  name: string;
  village: string;
  province: string;
  monthlyCapacityUnits: number;
  leadTimeDays: number;
  certifications: string[];
  reliabilityScore: number; // 0 - 100
  contactNote: string;
}

export interface SupplierProduct {
  id: string;
  sku: string;
  name: string;
  categoryId: Exclude<ProductCategoryId, 'all'>;
  supplierId: string;
  color: string;
  colorSwatch: string;
  shape: string;
  material: string;
  style: string;
  importCostUsd: number; // Giá nhập từ cơ sở SX trong nước (USD/SP)
  exportRefPriceUsd: number; // Giá xuất / bán buôn tham khảo quốc tế (USD/SP)
  moqUnits: number; // Số lượng đặt tối thiểu
  leadTimeDays: number;
  maxOrderUnitsMonth: number;
  marketFitByCountry: Record<string, number>; // 0 - 100 điểm phù hợp thị trường
  notes: string;
}
