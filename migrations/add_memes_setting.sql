-- Per-user setting for /lemon_off and /lemon_on: whether to send a meme after a practice report.
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS memes_enabled boolean DEFAULT true NOT NULL;
