import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';
import { createClient } from '@supabase/supabase-js';

const directory = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.join(directory, '.env') });

const args = process.argv.slice(2);
const apply = args.includes('--apply');
if (args.some((arg) => arg !== '--apply')) {
  throw new Error('Usage: npm run import:hcmc-hotels [-- --apply]');
}

const datasetPath = path.join(directory, 'data', 'hcmc-lodging-register.json');
const dataset = JSON.parse(await readFile(datasetPath, 'utf8'));
if (!Array.isArray(dataset.records) || dataset.records.length === 0) {
  throw new Error('The HCMC lodging dataset must contain a non-empty records array.');
}

const seenNames = new Set();
const hotels = [];
for (const record of dataset.records) {
  const name = String(record.tenCoSoLuuTruDuLich || '').trim();
  if (!name) throw new Error('The HCMC lodging dataset contains a record without a name.');
  const key = name.normalize('NFC').toLocaleLowerCase('vi');
  if (seenNames.has(key)) continue;
  seenNames.add(key);
  hotels.push({
    name,
    city: 'TP. Hồ Chí Minh',
    area: null,
    stars: null,
    rating: null,
    image_url: null,
    room_types: [],
  });
}

if (!apply) {
  console.log(`Validated ${hotels.length} unique HCMC lodging names from ${dataset.records.length} source rows.`);
  console.log('Dry run only. No Supabase records were changed.');
  console.log('Run npm run import:hcmc-hotels:apply to import names only (no rates or ratings).');
} else {
  const supabaseUrl = process.env.SUPABASE_URL;
  const serviceRoleKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!supabaseUrl || !serviceRoleKey) {
    throw new Error('Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in src/backend/.env.');
  }

  const supabase = createClient(supabaseUrl, serviceRoleKey, {
    auth: { autoRefreshToken: false, persistSession: false },
  });

  for (let index = 0; index < hotels.length; index += 100) {
    const { error } = await supabase
      .from('hotels')
      .upsert(hotels.slice(index, index + 100), { onConflict: 'name', ignoreDuplicates: true });
    if (error) throw error;
  }

  console.log(`Imported ${hotels.length} HCMC lodging names. No room prices or performance metrics were imported.`);
}
