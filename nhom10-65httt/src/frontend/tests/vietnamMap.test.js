import test from 'node:test';
import assert from 'node:assert/strict';
import { CITY_COORDS, MAP_HEIGHT, MAP_WIDTH, ARCHIPELAGOS, buildCityStats, buildScale, googleMapsLinks, levelOf, placeMarkers, project } from '../src/services/vietnamMap.js';

test('mọi điểm đến và hai quần đảo nằm trong khung bản đồ', () => {
  [...Object.values(CITY_COORDS), ...ARCHIPELAGOS.map((item) => item.coords)].forEach((coords) => {
    const [x, y] = project(coords);
    assert.ok(x > 0 && x < MAP_WIDTH && y > 0 && y < MAP_HEIGHT, `${coords}`);
  });
  assert.ok(project(CITY_COORDS['Hà Nội'])[1] < project(CITY_COORDS['Cần Thơ'])[1]);
});

test('gom khách sạn theo điểm đến, mỗi khách sạn có trọng số bằng nhau', () => {
  const hotels = [{ id: 1, name: 'A', city: 'Huế', stars: 4 }, { id: 2, name: 'B', city: 'Huế'.normalize('NFD'), stars: 5 }, { id: 3, name: 'C', city: 'Nơi khác' }];
  const prices = [
    { hotelId: 1, price: 1000000, source: 'Booking' }, { hotelId: 1, price: 3000000, source: 'ƯỚC TÍNH - x' },
    { hotelId: 2, price: 4000000, source: 'ƯỚC TÍNH - x' }, { hotelId: 2, price: 99, currency: 'USD', source: 'Booking' },
  ];
  const [hue, other] = buildCityStats(hotels, prices, [{ hotelId: 1, roomsSold: 60, roomsAvailable: 100 }, { hotelId: 2, roomsSold: 20, roomsAvailable: 100 }]);
  assert.deepEqual([hue.name, hue.count, hue.price, hue.occupancy], ['Huế', 2, 3000000, 40]);
  assert.deepEqual([hue.realPrices, hue.estimatedPrices], [1, 2]);
  assert.deepEqual([other.coords, other.price, other.occupancy], [null, null, null]);
});

test('các vòng tròn không chồng lên nhau', () => {
  const markers = placeMarkers(Object.entries(CITY_COORDS).map(([name, coords]) => ({ name, coords, count: 8 })));
  markers.forEach((a, i) => markers.slice(i + 1).forEach((b) => {
    assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= a.r + b.r, `${a.city.name} - ${b.city.name}`);
  }));
});

test('chia mức màu theo phân vị', () => {
  const limits = buildScale([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, null]);
  assert.deepEqual(limits, [2, 4, 6, 8, 10]);
  assert.deepEqual([levelOf(1, limits), levelOf(10, limits), levelOf(null, limits)], [0, 4, -1]);
  assert.deepEqual(buildScale([3, 3, 3]), [3]);
  assert.deepEqual(buildScale([]), []);
});

test('link Google Maps mã hóa đúng tên có dấu và ký tự đặc biệt', () => {
  const links = googleMapsLinks('Hotel & Spa #1', 'Đà Nẵng');
  Object.values(links).forEach((link) => assert.ok(new URL(link).hostname === 'www.google.com'));
  assert.equal(new URL(links.open).searchParams.get('query'), 'Hotel & Spa #1, Đà Nẵng, Việt Nam');
  assert.equal(new URL(links.embed).searchParams.get('q'), 'Hotel & Spa #1, Đà Nẵng, Việt Nam');
});
