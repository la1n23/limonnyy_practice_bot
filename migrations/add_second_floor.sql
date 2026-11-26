BEGIN;
-- Key/value bot settings editable from the admin menu (e.g. second_floor_chat_id).
CREATE TABLE IF NOT EXISTS public.settings (
    key   character varying PRIMARY KEY,
    value text
);
ALTER TABLE public.settings OWNER TO practice_bot;

-- Level rewards already given (the congratulation is sent once per user and level).
CREATE TABLE IF NOT EXISTS public.user_rewards (
    user_id bigint  NOT NULL,
    level   integer NOT NULL,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, level)
);
ALTER TABLE public.user_rewards OWNER TO practice_bot;

-- One-time invite links to the second floor issued by /access.
CREATE TABLE IF NOT EXISTS public.access_links (
    user_id     bigint NOT NULL,
    chat_id     bigint NOT NULL,
    invite_link text   NOT NULL,
    created     timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);
ALTER TABLE public.access_links ADD COLUMN IF NOT EXISTS active boolean NOT NULL DEFAULT true;
CREATE UNIQUE INDEX IF NOT EXISTS access_links_invite_link_idx
    ON public.access_links (invite_link);
ALTER TABLE public.access_links OWNER TO practice_bot;
COMMIT;
