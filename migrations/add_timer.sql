BEGIN;

CREATE TABLE IF NOT EXISTS public.practice_timers (
    id uuid PRIMARY KEY,
    user_id bigint NOT NULL,
    first_name text NOT NULL,
    username text,
    job_id integer NOT NULL,
    minutes integer NOT NULL CHECK (minutes BETWEEN 1 AND 1439),
    ends_at timestamptz NOT NULL,
    status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'cancelled', 'completed')),
    report text,
    refreshed boolean NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX IF NOT EXISTS practice_timers_one_running
    ON public.practice_timers (user_id) WHERE status = 'running';

CREATE TABLE IF NOT EXISTS public.practice_timer_posts (
    timer_id uuid NOT NULL REFERENCES public.practice_timers (id),
    chat_id bigint NOT NULL,
    message_id bigint,
    PRIMARY KEY (timer_id, chat_id),
    UNIQUE (chat_id, message_id)
);

ALTER TABLE public.jobs_updates ADD COLUMN IF NOT EXISTS timer_id uuid;
ALTER TABLE public.jobs_updates ADD COLUMN IF NOT EXISTS duration_minutes integer;
CREATE UNIQUE INDEX IF NOT EXISTS jobs_updates_timer_id_unique
    ON public.jobs_updates (timer_id) WHERE timer_id IS NOT NULL;

COMMIT;
