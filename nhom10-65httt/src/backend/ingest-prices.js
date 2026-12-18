import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';
import { createClient } from '@supabase/supabase-js';

const directory = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.join(directory, '.env') });

const [inputFile] = process.argv.slice(2);
if (!inputFile) {
  throw new Error('Usage: npm run ingest -- <path-to-json-file>');
}

const supabaseUrl = process.env.SUPABASE_URL;
const serviceRoleKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!supabaseUrl || !serviceRoleKey) {
  throw new Error('Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in src/backend/.env.');
}

const parsed = JSON.parse(await readFile(path.resolve(process.cwd(), inputFile), 'utf8'));
if (!Array.isArray(parsed) || parsed.length === 0) {
  throw new Error('The input JSON must contain a non-empty array of room-price records.');
}

const supabase = createClient(supabaseUrl, serviceRoleKey, {
  auth: { autoRefreshToken: false, persistSession: false },
});

const { data: hotels, error: hotelError } = await supabase
  .from('hotels')
  .select('id, name');
if (hotelError) throw hotelError;

const hotelIdsByName = new Map(hotels.map((hotel) => [hotel.name.trim().toLocaleLowerCase(), hotel.id]));
const invalidRows = [];
const rows = parsed.map((record, index) => {
  const hotelId = hotelIdsByName.get(String(record.hotel_name || '').trim().toLocaleLowerCase());
  const price = Number(record.price);
  const roomType = String(record.room_type || '').trim();
  const sourceName = String(record.source_name || '').trim();

  if (!hotelId || !roomType || !Number.isFinite(price) || price <= 0 || !sourceName) {
    invalidRows.push(index + 1);
    return null;
  }

  return {
    hotel_id: hotelId,
    room_type: roomType,
    price,
    currency: record.currency || 'VND',
    stay_date: record.stay_date || null,
    captured_at: record.captured_at || new Date().toISOString(),
    source_name: sourceName,
    source_url: record.source_url || null,
  };
});

if (invalidRows.length) {
  throw new Error(`Invalid records at JSON array positions: ${invalidRows.join(', ')}. Check hotel_name, room_type, positive price, and source_name.`);
}

for (let index = 0; index < rows.length; index += 500) {
  const { error } = await supabase
    .from('room_price_snapshots')
    .insert(rows.slice(index, index + 500));
  if (error) throw error;
}

console.log(`Imported ${rows.length} room-price snapshots.`);
