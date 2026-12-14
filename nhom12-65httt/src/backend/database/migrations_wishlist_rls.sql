-- ==============================================================================
-- MIGRATION: ĐỒNG BỘ USER_WISHLIST, SNAPSHOT TƯƠNG TÁC & SIẾT RLS USER_PROFILES
-- Chạy script này trong Supabase SQL Editor cho dự án NhaThueThongMinh
-- ==============================================================================

-- 1. Hỗ trợ snapshot fact_id khi tin gốc bị xóa khỏi fact_rental_listings
ALTER TABLE public.fact_user_interactions ADD COLUMN IF NOT EXISTS fact_id_snapshot UUID;
UPDATE public.fact_user_interactions SET fact_id_snapshot = fact_id WHERE fact_id_snapshot IS NULL AND fact_id IS NOT NULL;
ALTER TABLE public.fact_user_interactions ALTER COLUMN fact_id DROP NOT NULL;
ALTER TABLE public.fact_user_interactions DROP CONSTRAINT IF EXISTS fact_user_interactions_fact_id_fkey;
ALTER TABLE public.fact_user_interactions
    ADD CONSTRAINT fact_user_interactions_fact_id_fkey
    FOREIGN KEY (fact_id) REFERENCES public.fact_rental_listings(fact_id) ON DELETE SET NULL;

CREATE OR REPLACE FUNCTION public.snapshot_deleted_listing_interactions()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE public.fact_user_interactions
    SET fact_id_snapshot = OLD.fact_id
    WHERE fact_id = OLD.fact_id;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_snapshot_deleted_listing_interactions ON public.fact_rental_listings;
CREATE TRIGGER trg_snapshot_deleted_listing_interactions
BEFORE DELETE ON public.fact_rental_listings
FOR EACH ROW EXECUTE FUNCTION public.snapshot_deleted_listing_interactions();

-- 2. Tạo bảng user_wishlist đồng bộ Wishlist theo tài khoản
CREATE TABLE IF NOT EXISTS public.user_wishlist (
    user_id UUID NOT NULL REFERENCES public.user_profiles(user_id) ON DELETE CASCADE,
    fact_id UUID REFERENCES public.fact_rental_listings(fact_id) ON DELETE SET NULL,
    fact_id_snapshot UUID NOT NULL,
    listing_snapshot JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc'::text, now()),
    PRIMARY KEY (user_id, fact_id_snapshot)
);
ALTER TABLE public.user_wishlist ADD COLUMN IF NOT EXISTS listing_snapshot JSONB;

INSERT INTO public.user_wishlist (user_id, fact_id, fact_id_snapshot)
SELECT user_id, fact_id, fact_id_snapshot
FROM (
    SELECT DISTINCT ON (user_id, fact_id_snapshot)
        user_id, fact_id, fact_id_snapshot, action_type
    FROM public.fact_user_interactions
    WHERE user_id IS NOT NULL
      AND action_type IN ('wishlist', 'unwishlist')
      AND COALESCE(fact_id_snapshot, fact_id) IS NOT NULL
    ORDER BY user_id, fact_id_snapshot, created_at DESC, interaction_id DESC
) latest
WHERE action_type = 'wishlist'
ON CONFLICT (user_id, fact_id_snapshot) DO NOTHING;

CREATE INDEX IF NOT EXISTS idx_user_wishlist_fact ON public.user_wishlist (fact_id_snapshot);
ALTER TABLE public.user_wishlist ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Allow public access to user_wishlist" ON public.user_wishlist;
CREATE POLICY "Allow public access to user_wishlist" ON public.user_wishlist FOR ALL USING (true) WITH CHECK (true);

-- 3. Siết RLS bảng user_profiles (chỉ cho phép đọc và tự đăng ký role='user')
DROP POLICY IF EXISTS "Allow public access to user_profiles" ON public.user_profiles;
DROP POLICY IF EXISTS "Allow read user_profiles for backend auth" ON public.user_profiles;
DROP POLICY IF EXISTS "Allow self register user role only" ON public.user_profiles;
CREATE POLICY "Allow read user_profiles for backend auth" ON public.user_profiles FOR SELECT USING (true);
CREATE POLICY "Allow self register user role only" ON public.user_profiles FOR INSERT WITH CHECK (role = 'user');
