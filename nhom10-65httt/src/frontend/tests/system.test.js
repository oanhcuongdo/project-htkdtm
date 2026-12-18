import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, '..');

test('cấu trúc tệp nguồn frontend và cấu hình package.json đầy đủ', () => {
  const requiredFiles = [
    'index.html',
    'package.json',
    'src/main.jsx',
    'src/App.jsx',
    'src/data.js',
    'src/kpiAnalytics.js',
    'src/styles.css',
  ];

  for (const relPath of requiredFiles) {
    assert.ok(fs.existsSync(path.join(frontendRoot, relPath)), `Thiếu tệp: ${relPath}`);
  }

  const pkg = JSON.parse(fs.readFileSync(path.join(frontendRoot, 'package.json'), 'utf8'));
  assert.ok(pkg.scripts.dev);
  assert.ok(pkg.scripts.build);
  assert.ok(pkg.scripts.test);
  assert.ok(pkg.dependencies.react);
  assert.ok(pkg.dependencies['react-router-dom']);
  assert.ok(pkg.dependencies.recharts);
});

test('App.jsx khai báo đầy đủ các tuyến đường (routes) và tích hợp module kpiAnalytics', () => {
  const appSource = fs.readFileSync(path.join(frontendRoot, 'src/App.jsx'), 'utf8');
  const expectedRoutes = [
    'path="/"',
    'path="/prices"',
    'path="/anomalies"',
    'path="/revenue"',
    'path="/performance"',
    'path="/hotels"',
    'path="/hotels/:hotelId"',
    'path="/competitors"',
    'path="/insights"',
    'path="/reports"',
    'path="/data"',
    'path="/settings"',
    'path="/profile"',
  ];

  for (const route of expectedRoutes) {
    assert.ok(appSource.includes(route), `Thiếu route: ${route}`);
  }

  assert.ok(appSource.includes("from './services/kpiInsights'"));
  assert.ok(appSource.includes('buildSmartInsights'));
  assert.ok(appSource.includes('calculateRevenueScenario'));
  assert.ok(appSource.includes("from './components/AiInsightsPanel'"));
});
