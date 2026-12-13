-- PostgreSQL 17. Restore into an empty database with psql -v ON_ERROR_STOP=1.
-- Production schema and aggregate counts only. All activity is simulated.
-- Sticker definitions and response defaults come from the project's init.sql.
BEGIN;
SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

CREATE SCHEMA IF NOT EXISTS public;
SET default_tablespace = '';
SET default_table_access_method = heap;

CREATE TABLE public.access_links (
    user_id bigint NOT NULL,
    chat_id bigint NOT NULL,
    invite_link text NOT NULL,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    active boolean DEFAULT true NOT NULL
);

CREATE TABLE public.chats (
    id bigint,
    title character varying,
    jobs_type integer,
    greeting character varying,
    is_enabled boolean DEFAULT true
);

CREATE TABLE public.chats_connection (
    child bigint,
    parent bigint
);

CREATE TABLE public.comment_prompts (
    chat_id bigint NOT NULL,
    message_id bigint NOT NULL,
    user_id bigint NOT NULL,
    job_id integer NOT NULL,
    day integer NOT NULL,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    sticker_message_id bigint,
    sticker_id integer
);

CREATE SEQUENCE public.job_type_seq
    START WITH 9
    INCREMENT BY 1
    MINVALUE 9
    NO MAXVALUE
    CACHE 1;

CREATE TABLE public.jobs (
    id integer NOT NULL,
    type integer,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    message_id bigint,
    chat_id bigint,
    order_number integer
);

CREATE TABLE public.jobs_comments (
    user_id bigint NOT NULL,
    job_id integer NOT NULL,
    day integer NOT NULL,
    sticker_id integer,
    chat_id bigint NOT NULL,
    sticker_message_id bigint NOT NULL,
    text text NOT NULL,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);

CREATE SEQUENCE public.jobs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.jobs_id_seq OWNED BY public.jobs.id;

CREATE TABLE public.jobs_posts (
    job_id integer NOT NULL,
    chat_id bigint NOT NULL,
    message_id bigint NOT NULL
);

CREATE TABLE public.jobs_types (
    id integer NOT NULL,
    type character varying(40)
);

CREATE SEQUENCE public.jobs_types_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.jobs_types_id_seq OWNED BY public.jobs_types.id;

CREATE TABLE public.jobs_updates (
    user_id bigint,
    job_id integer,
    sticker_id integer,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    message_id bigint,
    chat_id bigint,
    timer_id uuid,
    duration_minutes integer
);

CREATE TABLE public.mute_votes (
    chat_id bigint NOT NULL,
    target_id bigint NOT NULL,
    voter_id bigint NOT NULL
);

CREATE TABLE public.plus_data (
    chat_id bigint,
    message_id bigint,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    user_id bigint
);

CREATE TABLE public.post_templates (
    job_type integer DEFAULT nextval('public.job_type_seq'::regclass),
    photo_id text,
    caption text
);

CREATE TABLE public.practice_timer_posts (
    timer_id uuid NOT NULL,
    chat_id bigint NOT NULL,
    message_id bigint
);

CREATE TABLE public.practice_timers (
    id uuid NOT NULL,
    user_id bigint NOT NULL,
    first_name text NOT NULL,
    username text,
    job_id integer NOT NULL,
    minutes integer NOT NULL,
    ends_at timestamp with time zone NOT NULL,
    status text DEFAULT 'running'::text NOT NULL,
    report text,
    refreshed boolean DEFAULT false NOT NULL,
    CONSTRAINT practice_timers_minutes_check CHECK (((minutes >= 1) AND (minutes <= 1439))),
    CONSTRAINT practice_timers_status_check CHECK ((status = ANY (ARRAY['running'::text, 'cancelled'::text, 'completed'::text])))
);

CREATE TABLE public.reminder_settings (
    photo_id text,
    message text
);

CREATE TABLE public.response_types (
    id integer NOT NULL,
    type character varying(40)
);

CREATE SEQUENCE public.response_types_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.response_types_id_seq OWNED BY public.response_types.id;

CREATE TABLE public.responses (
    job_type integer NOT NULL,
    phrase text,
    response_type integer NOT NULL
);

CREATE TABLE public.settings (
    key character varying NOT NULL,
    value text
);

CREATE TABLE public.stickers (
    id integer NOT NULL,
    text_id character varying(100),
    power integer,
    set_name character varying(100)
);

CREATE SEQUENCE public.stickers_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.stickers_id_seq OWNED BY public.stickers.id;

CREATE TABLE public.user_rewards (
    user_id bigint NOT NULL,
    level integer NOT NULL,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE public.users (
    id bigint NOT NULL,
    username character varying(100),
    first_name character varying(100),
    is_admin boolean DEFAULT false,
    memes_enabled boolean DEFAULT true NOT NULL
);

ALTER TABLE ONLY public.jobs ALTER COLUMN id SET DEFAULT nextval('public.jobs_id_seq'::regclass);

ALTER TABLE ONLY public.jobs_types ALTER COLUMN id SET DEFAULT nextval('public.jobs_types_id_seq'::regclass);

ALTER TABLE ONLY public.response_types ALTER COLUMN id SET DEFAULT nextval('public.response_types_id_seq'::regclass);

ALTER TABLE ONLY public.stickers ALTER COLUMN id SET DEFAULT nextval('public.stickers_id_seq'::regclass);

ALTER TABLE ONLY public.comment_prompts
    ADD CONSTRAINT comment_prompts_pkey PRIMARY KEY (chat_id, message_id);

ALTER TABLE ONLY public.jobs_comments
    ADD CONSTRAINT jobs_comments_pkey PRIMARY KEY (chat_id, sticker_message_id);

ALTER TABLE ONLY public.jobs_posts
    ADD CONSTRAINT jobs_posts_pkey PRIMARY KEY (chat_id, message_id);

ALTER TABLE ONLY public.mute_votes
    ADD CONSTRAINT mute_votes_pkey PRIMARY KEY (chat_id, target_id, voter_id);

ALTER TABLE ONLY public.practice_timer_posts
    ADD CONSTRAINT practice_timer_posts_chat_id_message_id_key UNIQUE (chat_id, message_id);

ALTER TABLE ONLY public.practice_timer_posts
    ADD CONSTRAINT practice_timer_posts_pkey PRIMARY KEY (timer_id, chat_id);

ALTER TABLE ONLY public.practice_timers
    ADD CONSTRAINT practice_timers_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.responses
    ADD CONSTRAINT responses_pk PRIMARY KEY (job_type, response_type);

ALTER TABLE ONLY public.settings
    ADD CONSTRAINT settings_pkey PRIMARY KEY (key);

ALTER TABLE ONLY public.user_rewards
    ADD CONSTRAINT user_rewards_pkey PRIMARY KEY (user_id, level);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

CREATE UNIQUE INDEX access_links_invite_link_idx ON public.access_links USING btree (invite_link);

CREATE UNIQUE INDEX jobs_updates_timer_id_unique ON public.jobs_updates USING btree (timer_id) WHERE (timer_id IS NOT NULL);

CREATE UNIQUE INDEX practice_timers_one_running ON public.practice_timers USING btree (user_id) WHERE (status = 'running'::text);

ALTER TABLE ONLY public.practice_timer_posts
    ADD CONSTRAINT practice_timer_posts_timer_id_fkey FOREIGN KEY (timer_id) REFERENCES public.practice_timers(id);

INSERT INTO public.jobs_types (id, type) VALUES (1, 'Йога');
INSERT INTO public.response_types (id, type) VALUES (1, 'Тип 1');
INSERT INTO public.response_types (id, type) VALUES (2, 'Тип 2');
INSERT INTO public.response_types (id, type) VALUES (3, 'Тип 3');
INSERT INTO public.response_types (id, type) VALUES (4, 'Тип 4');
INSERT INTO public.response_types (id, type) VALUES (5, 'Тип 5');
INSERT INTO public.responses (job_type, phrase, response_type) VALUES (1, 'Так держать!', 1);
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (1, 'AgADspMAAnxuiUs', 1, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (2, 'AgADSpYAAvcdiEs', 5, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (3, 'AgADkKAAAjCWiEs', 15, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (4, 'AgADoZcAAleaiUs', 30, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (5, 'AgADvokAAurjkEs', 60, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (6, 'AgADe5EAAgRjiUs', 120, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (7, 'AgADE4cAAkAWkUs', 240, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.reminder_settings (photo_id, message) VALUES (NULL, NULL);
INSERT INTO public.post_templates (job_type, photo_id, caption)
VALUES (1, 'None', 'Пятидневка №N');
INSERT INTO public.chats (id, title, jobs_type, is_enabled)
VALUES (-1, 'Пример', 1, false);
INSERT INTO public.users (id, first_name)
SELECT n, 'Участник ' || n FROM generate_series(1, 29) AS n;
INSERT INTO public.jobs (id, type, created, message_id, chat_id, order_number)
SELECT n, 1, timestamp '2000-01-03' + (n-1) * interval '7 days', n, -1, n
FROM generate_series(1, 5) AS n;
INSERT INTO public.jobs_posts (job_id, chat_id, message_id)
SELECT id, chat_id, message_id FROM public.jobs;

-- Distribute the duration totals across fictitious participants and weeks.
WITH totals(sticker_id, entries) AS (
    VALUES (1, 66), (2, 199), (3, 71), (4, 97), (5, 104), (6, 9), (7, 45)
), samples AS (
    SELECT sticker_id, row_number() OVER (ORDER BY i, sticker_id) - 1 AS n
    FROM totals CROSS JOIN LATERAL generate_series(1, entries) AS i
)
INSERT INTO public.jobs_updates (user_id, job_id, sticker_id, created, message_id, chat_id)
SELECT 1 + n % 29, j.id, s.sticker_id,
       j.created + (n / 25 % 5) * interval '1 day' + (n % 25) * interval '30 minutes',
       100 + n, j.chat_id
FROM samples s JOIN public.jobs j ON j.id = 1 + n / 125;

SELECT pg_catalog.setval('public.jobs_id_seq', 5);
SELECT pg_catalog.setval('public.jobs_types_id_seq', 1);
SELECT pg_catalog.setval('public.response_types_id_seq', 5);
SELECT pg_catalog.setval('public.stickers_id_seq', 7);
COMMIT;
