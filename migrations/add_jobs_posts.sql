BEGIN;
-- One five-day challenge (jobs row) can be pinned in several chats.
-- Every pinned leaderboard post of a challenge lives here; all of them are edited together.
CREATE TABLE IF NOT EXISTS public.jobs_posts (
    job_id     integer NOT NULL,
    chat_id    bigint  NOT NULL,
    message_id bigint  NOT NULL,
    PRIMARY KEY (chat_id, message_id)
);

ALTER TABLE public.jobs_posts OWNER TO practice_bot;

INSERT INTO public.jobs_posts (job_id, chat_id, message_id)
    SELECT id, chat_id, message_id FROM public.jobs
    WHERE message_id IS NOT NULL AND chat_id IS NOT NULL
ON CONFLICT DO NOTHING;

-- Before this migration every chat got its own job. Running jobs of the same type
-- (same week) are merged into the earliest one, so all their chats share one leaderboard.
CREATE TEMP TABLE merge_jobs AS
    SELECT id, min(id) OVER (PARTITION BY type, created) AS keep_id
    FROM public.jobs
    WHERE type != 0 AND date_part('day', now() - created) < 7;
DELETE FROM merge_jobs WHERE id = keep_id;

UPDATE public.jobs_posts t      SET job_id = m.keep_id FROM merge_jobs m WHERE t.job_id = m.id;
UPDATE public.jobs_updates t    SET job_id = m.keep_id FROM merge_jobs m WHERE t.job_id = m.id;
UPDATE public.jobs_comments t   SET job_id = m.keep_id FROM merge_jobs m WHERE t.job_id = m.id;
UPDATE public.comment_prompts t SET job_id = m.keep_id FROM merge_jobs m WHERE t.job_id = m.id;
DELETE FROM public.jobs WHERE id IN (SELECT id FROM merge_jobs);
DROP TABLE merge_jobs;
COMMIT;
