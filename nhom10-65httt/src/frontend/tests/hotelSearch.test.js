import test from 'node:test';
import assert from 'node:assert/strict';
import { searchHotels } from '../src/services/hotelSearch.js';

const hotels = [
  { id: 1, name: 'Sài Gòn Central', city: 'TP. Hồ Chí Minh', area: 'Quận 1' },
  { id: 2, name: 'Hanoi Riverside', city: 'Hà Nội', area: 'Hoàn Kiếm' },
  { id: 3, name: 'Đà Nẵng Bay', city: 'Đà Nẵng', area: 'Sơn Trà' },
];

test('hotel search matches names, cities, and areas without case sensitivity', () => {
  assert.deepEqual(searchHotels(hotels, 'SAI GON'), [hotels[0]]);
  assert.deepEqual(searchHotels(hotels, 'hà nội'), [hotels[1]]);
  assert.deepEqual(searchHotels(hotels, 'sơn trà'), [hotels[2]]);
});

test('hotel search limits suggestions and returns no results for a blank query', () => {
  assert.equal(searchHotels(hotels, 'a', 1).length, 1);
  assert.deepEqual(searchHotels(hotels, '  '), []);
});
