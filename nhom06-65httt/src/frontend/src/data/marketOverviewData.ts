export type ProductCategoryId =
  | 'all'
  | 'household'
  | 'decor'
  | 'tableware'
  | 'artisan';

export type QuarterFilter = 'all' | 'Q1' | 'Q2' | 'Q3' | 'Q4';

export type MetricMode = 'value' | 'volume';

export interface CategoryMeta {
  id: Exclude<ProductCategoryId, 'all'>;
  name: string;
  shortName: string;
  hsCode: string;
  color: string;
  bgSoft: string;
  textColor: string;
}

export interface CountryMeta {
  code: string;
  name: string;
  region: 'Bắc Mỹ' | 'Châu Á' | 'Châu Âu' | 'Châu Đại Dương';
  flag: string;
  color: string;
  preferredStyle: string;
  preferredColors: string;
  tariffNote: string;
  vnAdvantage: string;
}

export interface TradeFactRecord {
  year: number;
  quarter: Exclude<QuarterFilter, 'all'>;
  countryCode: string;
  categoryId: Exclude<ProductCategoryId, 'all'>;
  importValueUsdM: number; // Triệu USD
  importVolumeTons: number; // Tấn
  searchInterestIndex: number; // Google Trends 0 - 100
  vietnamSharePct: number; // Thị phần gốm sứ VN (%)
  avgUnitPriceUsdKg: number; // Đơn giá bình quân USD/kg
}

export interface CompetitorShare {
  countryCode: string;
  origins: {
    name: string;
    sharePct: number;
    color: string;
  }[];
}

export interface CountrySummaryRow {
  country: CountryMeta;
  importValueUsdM: number;
  prevImportValueUsdM: number;
  yoyGrowthPct: number;
  cagr2125Pct: number;
  cagr1923Pct: number;
  importVolumeTons: number;
  marketSharePct: number;
  avgSearchIndex: number;
  avgVnSharePct: number;
  potentialScore: number; // 0 - 100 composite score
  topCategory: CategoryMeta;
  categoryBreakdown: Record<Exclude<ProductCategoryId, 'all'>, number>;
  tier: 'star' | 'anchor' | 'emerging' | 'stable';
}

const DEFAULT_FALLBACK_CATEGORY: CategoryMeta = {
  id: 'household',
  name: 'Bát đĩa bàn ăn',
  shortName: 'Bát đĩa bàn ăn',
  hsCode: 'HS 6912',
  color: '#4F46E5',
  bgSoft: 'bg-indigo-50',
  textColor: 'text-indigo-700',
};

export function computeCountrySummaries(params: {
  selectedYear: number | 'all';
  selectedQuarter: QuarterFilter;
  selectedCategory: ProductCategoryId;
  selectedCountries: string[];
  tradeFacts: TradeFactRecord[];
  countries: CountryMeta[];
  categories: CategoryMeta[];
  availableYears?: number[];
}): CountrySummaryRow[] {
  const {
    selectedYear,
    selectedQuarter,
    selectedCategory,
    selectedCountries,
    tradeFacts,
    countries,
    categories,
    availableYears,
  } = params;

  if (!countries.length || !tradeFacts.length) {
    return [];
  }

  const yearsInData =
    availableYears && availableYears.length > 0
      ? [...availableYears].sort((a, b) => a - b)
      : Array.from(new Set(tradeFacts.map((r) => r.year))).sort((a, b) => a - b);

  const minYear = yearsInData[0] ?? 2019;
  const maxYear = yearsInData[yearsInData.length - 1] ?? 2023;
  const activeYear = selectedYear === 'all' ? maxYear : selectedYear;
  const prevYear = activeYear > minYear ? activeYear - 1 : minYear;
  const cagrSpan = Math.max(1, maxYear - minYear);

  const targetCountries =
    selectedCountries.length > 0
      ? countries.filter((c) => selectedCountries.includes(c.code))
      : countries;

  const matchesFilter = (r: TradeFactRecord, yearOverride?: number) => {
    const yOk =
      yearOverride !== undefined
        ? r.year === yearOverride
        : selectedYear === 'all'
          ? true
          : r.year === selectedYear;
    const qOk = selectedQuarter === 'all' ? true : r.quarter === selectedQuarter;
    const cOk = selectedCategory === 'all' ? true : r.categoryId === selectedCategory;
    return yOk && qOk && cOk;
  };

  const totalMarketValueAllSelectedCountries = targetCountries.reduce((acc, country) => {
    const rows = tradeFacts.filter((r) => r.countryCode === country.code && matchesFilter(r));
    return acc + rows.reduce((s, r) => s + r.importValueUsdM, 0);
  }, 0);

  const rawList = targetCountries.map((country) => {
    const currRows = tradeFacts.filter((r) => r.countryCode === country.code && matchesFilter(r));
    const currYearRows = tradeFacts.filter(
      (r) => r.countryCode === country.code && matchesFilter(r, activeYear)
    );
    const prevYearRows = tradeFacts.filter(
      (r) => r.countryCode === country.code && matchesFilter(r, prevYear)
    );

    const importValueUsdM = currRows.reduce((s, r) => s + r.importValueUsdM, 0);
    const importVolumeTons = currRows.reduce((s, r) => s + r.importVolumeTons, 0);

    const currYearVal = currYearRows.reduce((s, r) => s + r.importValueUsdM, 0);
    const prevYearVal = prevYearRows.reduce((s, r) => s + r.importValueUsdM, 0);

    let yoyGrowthPct = 0;
    if (activeYear > minYear && prevYearVal > 0) {
      yoyGrowthPct = ((currYearVal - prevYearVal) / prevYearVal) * 100;
    } else if (yearsInData.length >= 2) {
      const nextYearVal = tradeFacts
        .filter((r) => r.countryCode === country.code && matchesFilter(r, minYear + 1))
        .reduce((s, r) => s + r.importValueUsdM, 0);
      yoyGrowthPct = currYearVal > 0 ? ((nextYearVal - currYearVal) / currYearVal) * 100 : 0;
    }

    const valStart = tradeFacts
      .filter((r) => r.countryCode === country.code && matchesFilter(r, minYear))
      .reduce((s, r) => s + r.importValueUsdM, 0);
    const valEnd = tradeFacts
      .filter((r) => r.countryCode === country.code && matchesFilter(r, maxYear))
      .reduce((s, r) => s + r.importValueUsdM, 0);
    const cagr2125Pct =
      valStart > 0 && valEnd > 0 ? (Math.pow(valEnd / valStart, 1 / cagrSpan) - 1) * 100 : 0;

    const avgSearchIndex =
      currRows.length > 0
        ? currRows.reduce((s, r) => s + r.searchInterestIndex, 0) / currRows.length
        : 0;

    const avgVnSharePct =
      currRows.length > 0
        ? currRows.reduce((s, r) => s + r.vietnamSharePct, 0) / currRows.length
        : 0;

    const categoryBreakdown: Record<Exclude<ProductCategoryId, 'all'>, number> = {
      household: 0,
      decor: 0,
      tableware: 0,
      artisan: 0,
    };
    for (const r of currRows) {
      categoryBreakdown[r.categoryId] += r.importValueUsdM;
    }

    const fullCatRows = tradeFacts.filter(
      (r) =>
        r.countryCode === country.code &&
        (selectedYear === 'all' ? true : r.year === selectedYear) &&
        (selectedQuarter === 'all' ? true : r.quarter === selectedQuarter)
    );
    const fullBreakdown: Record<Exclude<ProductCategoryId, 'all'>, number> = {
      household: 0,
      decor: 0,
      tableware: 0,
      artisan: 0,
    };
    for (const r of fullCatRows) {
      fullBreakdown[r.categoryId] += r.importValueUsdM;
    }
    const topCatId = (Object.entries(fullBreakdown).sort((a, b) => b[1] - a[1])[0]?.[0] ??
      'household') as Exclude<ProductCategoryId, 'all'>;
    const topCategory =
      categories.find((c) => c.id === topCatId) ?? categories[0] ?? DEFAULT_FALLBACK_CATEGORY;

    const marketSharePct =
      totalMarketValueAllSelectedCountries > 0
        ? (importValueUsdM / totalMarketValueAllSelectedCountries) * 100
        : 0;

    return {
      country,
      importValueUsdM: Number(importValueUsdM.toFixed(1)),
      prevImportValueUsdM: Number(prevYearVal.toFixed(1)),
      yoyGrowthPct: Number(yoyGrowthPct.toFixed(1)),
      cagr2125Pct: Number(cagr2125Pct.toFixed(1)),
      cagr1923Pct: Number(cagr2125Pct.toFixed(1)),
      importVolumeTons,
      marketSharePct: Number(marketSharePct.toFixed(1)),
      avgSearchIndex: Math.round(avgSearchIndex),
      avgVnSharePct: Number(avgVnSharePct.toFixed(1)),
      topCategory,
      categoryBreakdown,
    };
  });

  const maxVal = Math.max(...rawList.map((r) => r.importValueUsdM), 1);
  const maxGrowth = Math.max(...rawList.map((r) => r.yoyGrowthPct), 1);
  const avgVal = rawList.reduce((s, r) => s + r.importValueUsdM, 0) / Math.max(rawList.length, 1);
  const avgGrowth = rawList.reduce((s, r) => s + r.yoyGrowthPct, 0) / Math.max(rawList.length, 1);

  return rawList
    .map((item) => {
      const scaleScore = (item.importValueUsdM / maxVal) * 40;
      const growthScore = (Math.max(0, item.yoyGrowthPct) / Math.max(maxGrowth, 1)) * 35;
      const trendScore = (item.avgSearchIndex / 100) * 25;
      const potentialScore = Math.min(99, Math.round(scaleScore + growthScore + trendScore));

      let tier: CountrySummaryRow['tier'] = 'stable';
      if (item.importValueUsdM >= avgVal && item.yoyGrowthPct >= avgGrowth) {
        tier = 'star';
      } else if (item.importValueUsdM >= avgVal && item.yoyGrowthPct < avgGrowth) {
        tier = 'anchor';
      } else if (item.importValueUsdM < avgVal && item.yoyGrowthPct >= avgGrowth) {
        tier = 'emerging';
      } else {
        tier = 'stable';
      }

      return {
        ...item,
        potentialScore,
        tier,
      };
    })
    .sort((a, b) => b.importValueUsdM - a.importValueUsdM);
}

export interface TimeSeriesPoint {
  label: string;
  subLabel: string;
  importValueUsdM: number;
  importVolumeTons: number;
  yoyGrowthPct: number | null;
  searchIndex: number;
}

export function computeTimeSeries(params: {
  granularity: 'yearly' | 'quarterly';
  selectedYear: number | 'all';
  selectedQuarter: QuarterFilter;
  selectedCategory: ProductCategoryId;
  selectedCountries: string[];
  tradeFacts: TradeFactRecord[];
  availableYears?: number[];
}): TimeSeriesPoint[] {
  const {
    granularity,
    selectedYear,
    selectedQuarter,
    selectedCategory,
    selectedCountries,
    tradeFacts,
    availableYears,
  } = params;

  if (!tradeFacts.length) {
    return [];
  }

  const yearsInData =
    availableYears && availableYears.length > 0
      ? [...availableYears].sort((a, b) => a - b)
      : Array.from(new Set(tradeFacts.map((r) => r.year))).sort((a, b) => a - b);

  const minYear = yearsInData[0] ?? 2019;

  const filterCountryCat = (r: TradeFactRecord) =>
    (selectedCountries.length === 0 || selectedCountries.includes(r.countryCode)) &&
    (selectedCategory === 'all' || r.categoryId === selectedCategory);

  if (granularity === 'yearly') {
    const points = yearsInData.map((year) => {
      const rows = tradeFacts.filter(
        (r) =>
          r.year === year &&
          (selectedQuarter === 'all' || r.quarter === selectedQuarter) &&
          filterCountryCat(r)
      );
      const val = rows.reduce((s, r) => s + r.importValueUsdM, 0);
      const vol = rows.reduce((s, r) => s + r.importVolumeTons, 0);
      const search =
        rows.length > 0 ? rows.reduce((s, r) => s + r.searchInterestIndex, 0) / rows.length : 0;

      return {
        year,
        val,
        vol,
        search: Math.round(search),
      };
    });

    return points.map((p, idx) => {
      const prev = idx > 0 ? points[idx - 1].val : null;
      const yoy = prev && prev > 0 ? Number((((p.val - prev) / prev) * 100).toFixed(1)) : null;
      return {
        label: String(p.year),
        subLabel: selectedQuarter === 'all' ? 'Cả năm' : selectedQuarter,
        importValueUsdM: Number(p.val.toFixed(1)),
        importVolumeTons: p.vol,
        yoyGrowthPct: yoy,
        searchIndex: p.search,
      };
    });
  }

  const yearsToShow =
    selectedYear === 'all'
      ? yearsInData.slice(-3)
      : [Math.max(minYear, selectedYear - 1), selectedYear].filter(
          (v, i, arr) => arr.indexOf(v) === i
        );
  const quarters: Exclude<QuarterFilter, 'all'>[] = ['Q1', 'Q2', 'Q3', 'Q4'];
  const rawQuarters: {
    year: number;
    quarter: Exclude<QuarterFilter, 'all'>;
    val: number;
    vol: number;
    search: number;
  }[] = [];

  for (const year of yearsToShow) {
    for (const q of quarters) {
      const rows = tradeFacts.filter(
        (r) => r.year === year && r.quarter === q && filterCountryCat(r)
      );
      const val = rows.reduce((s, r) => s + r.importValueUsdM, 0);
      const vol = rows.reduce((s, r) => s + r.importVolumeTons, 0);
      const search =
        rows.length > 0 ? rows.reduce((s, r) => s + r.searchInterestIndex, 0) / rows.length : 0;
      rawQuarters.push({ year, quarter: q, val, vol, search: Math.round(search) });
    }
  }

  return rawQuarters.map((item) => {
    const prevYearSameQ = tradeFacts
      .filter(
        (r) => r.year === item.year - 1 && r.quarter === item.quarter && filterCountryCat(r)
      )
      .reduce((s, r) => s + r.importValueUsdM, 0);

    const yoy =
      prevYearSameQ > 0
        ? Number((((item.val - prevYearSameQ) / prevYearSameQ) * 100).toFixed(1))
        : null;

    return {
      label: `${item.quarter}/${String(item.year).slice(2)}`,
      subLabel: `${item.quarter} ${item.year}`,
      importValueUsdM: Number(item.val.toFixed(1)),
      importVolumeTons: item.vol,
      yoyGrowthPct: yoy,
      searchIndex: item.search,
    };
  });
}

export function formatUsdMillions(valueM: number): string {
  if (valueM >= 1000) {
    return `$${(valueM / 1000).toFixed(2)} Tỷ`;
  }
  return `$${valueM.toLocaleString('en-US', { maximumFractionDigits: 1 })} Tr`;
}

export function formatTons(tons: number): string {
  if (tons >= 1000) {
    return `${(tons / 1000).toFixed(1)}K tấn`;
  }
  return `${tons.toLocaleString('en-US')} tấn`;
}
