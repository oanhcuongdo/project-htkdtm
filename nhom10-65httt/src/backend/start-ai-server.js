import dns from 'node:dns';
import dotenv from 'dotenv';
import { createClient } from '@supabase/supabase-js';
import { GEMINI_MODEL, createAiServer } from './ai-server.js';

dns.setDefaultResultOrder('ipv4first');
dotenv.config();

const supabaseUrl = process.env.SUPABASE_URL;
const supabaseKey = process.env.SUPABASE_ANON_KEY || process.env.SUPABASE_PUBLISHABLE_KEY;
if (!supabaseUrl || !supabaseKey) {
  throw new Error('AI proxy cần SUPABASE_URL và SUPABASE_ANON_KEY trong src/backend/.env.');
}

const supabase = createClient(supabaseUrl, supabaseKey, {
  auth: { autoRefreshToken: false, persistSession: false },
});
const port = Number(process.env.AI_PORT || 3001);
const host = process.env.AI_HOST || '127.0.0.1';
const primaryModel = (process.env.GEMINI_MODEL || '').trim() || 'gemini-3.5-flash-lite';
const fallbackModels = [GEMINI_MODEL, 'gemini-3.5-flash-lite'].filter((item) => item !== primaryModel);

const server = createAiServer({
  apiKey: process.env.GEMINI_API_KEY,
  model: primaryModel,
  fallbackModels,
  createSupabaseForToken: (accessToken) => createClient(supabaseUrl, supabaseKey, {
    global: { headers: { Authorization: `Bearer ${accessToken}` } },
    auth: { autoRefreshToken: false, persistSession: false },
  }),
});

server.listen(port, host, () => {
  console.log(`Hotel BI AI proxy listening on http://${host}:${port} (model: ${primaryModel}, fallback: ${fallbackModels.join(', ') || 'none'})`);
});
