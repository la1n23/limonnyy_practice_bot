-- Per-sticker comments: link each comment to the exact sticker that created it.
ALTER TABLE public.jobs_updates ADD COLUMN IF NOT EXISTS message_id bigint;
ALTER TABLE public.jobs_updates ADD COLUMN IF NOT EXISTS chat_id bigint;

ALTER TABLE public.comment_prompts ADD COLUMN IF NOT EXISTS sticker_message_id bigint;
ALTER TABLE public.comment_prompts ADD COLUMN IF NOT EXISTS sticker_id integer;

DROP TABLE IF EXISTS public.jobs_comments;
CREATE TABLE public.jobs_comments (
    user_id bigint NOT NULL,
    job_id integer NOT NULL,
    day integer NOT NULL,
    sticker_id integer,
    chat_id bigint NOT NULL,
    sticker_message_id bigint NOT NULL,
    text text NOT NULL,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (chat_id, sticker_message_id)
);
