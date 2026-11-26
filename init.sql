--
-- PostgreSQL database dump
--

-- Dumped from database version 13.8 (Debian 13.8-1.pgdg90+1)
-- Dumped by pg_dump version 13.8 (Debian 13.8-1.pgdg90+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: chats; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.chats (
    id bigint,
    title character varying,
    jobs_type integer,
    greeting character varying,
    is_enabled boolean DEFAULT true
);

INSERT INTO public.chats (id, title, jobs_type, greeting, is_enabled) VALUES (-1002552431918, 'Тест лимонная практика чат', 1, 'привет', true);

ALTER TABLE public.chats OWNER TO practice_bot;

--
-- Name: chats_connection; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.chats_connection (
    child bigint,
    parent bigint
);


ALTER TABLE public.chats_connection OWNER TO practice_bot;

--
-- Name: job_type_seq; Type: SEQUENCE; Schema: public; Owner: practice_bot
--

CREATE SEQUENCE public.job_type_seq
    START WITH 9
    INCREMENT BY 1
    MINVALUE 9
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.job_type_seq OWNER TO practice_bot;

--
-- Name: jobs; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.jobs (
    id integer NOT NULL,
    type integer,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    message_id bigint,
    chat_id bigint,
    order_number integer
);


ALTER TABLE public.jobs OWNER TO practice_bot;

--
-- Name: jobs_id_seq; Type: SEQUENCE; Schema: public; Owner: practice_bot
--

CREATE SEQUENCE public.jobs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.jobs_id_seq OWNER TO practice_bot;

--
-- Name: jobs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: practice_bot
--

ALTER SEQUENCE public.jobs_id_seq OWNED BY public.jobs.id;


--
-- Name: jobs_posts; Type: TABLE; Schema: public; Owner: practice_bot
-- Every pinned leaderboard post of a five-day challenge (one challenge, many chats).
--

CREATE TABLE public.jobs_posts (
    job_id     integer NOT NULL,
    chat_id    bigint  NOT NULL,
    message_id bigint  NOT NULL,
    PRIMARY KEY (chat_id, message_id)
);


ALTER TABLE public.jobs_posts OWNER TO practice_bot;


--
-- Name: jobs_types; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.jobs_types (
    id integer NOT NULL,
    type character varying(40)
);

INSERT INTO public.jobs_types (id, type) VALUES (1, 'Йога');

ALTER TABLE public.jobs_types OWNER TO practice_bot;

--
-- Name: jobs_types_id_seq; Type: SEQUENCE; Schema: public; Owner: practice_bot
--

CREATE SEQUENCE public.jobs_types_id_seq
    AS integer
    START WITH 2
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.jobs_types_id_seq OWNER TO practice_bot;

--
-- Name: jobs_types_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: practice_bot
--

ALTER SEQUENCE public.jobs_types_id_seq OWNED BY public.jobs_types.id;


--
-- Name: jobs_updates; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.jobs_updates (
    user_id bigint,
    job_id integer,
    sticker_id integer,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.jobs_updates OWNER TO practice_bot;

--
-- Name: plus_data; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.plus_data (
    chat_id bigint,
    message_id bigint,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    user_id bigint
);


ALTER TABLE public.plus_data OWNER TO practice_bot;

--
-- Name: post_templates; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.post_templates (
    job_type integer DEFAULT nextval('public.job_type_seq'::regclass),
    photo_id text,
    caption text
);

INSERT INTO public.post_templates (job_type, photo_id, caption) VALUES (1, 'None', 'Ты молодец!');


ALTER TABLE public.post_templates OWNER TO practice_bot;

--
-- Name: response_types; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.response_types (
    id integer NOT NULL,
    type character varying(40)
);

INSERT INTO public.response_types (id, type) VALUES (1, 'Тип 1');
INSERT INTO public.response_types (id, type) VALUES (2, 'Тип 2');
INSERT INTO public.response_types (id, type) VALUES (3, 'Тип 3');
INSERT INTO public.response_types (id, type) VALUES (4, 'Тип 4');
INSERT INTO public.response_types (id, type) VALUES (5, 'Тип 5');


ALTER TABLE public.response_types OWNER TO practice_bot;

--
-- Name: response_types_id_seq; Type: SEQUENCE; Schema: public; Owner: practice_bot
--

CREATE SEQUENCE public.response_types_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.response_types_id_seq OWNER TO practice_bot;

--
-- Name: response_types_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: practice_bot
--

ALTER SEQUENCE public.response_types_id_seq OWNED BY public.response_types.id;


--
-- Name: responses; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.responses (
    job_type integer NOT NULL,
    phrase text,
    response_type integer NOT NULL
);

INSERT INTO public.responses (job_type, phrase, response_type) VALUES (1, 'Так держать!', 1);


ALTER TABLE public.responses OWNER TO practice_bot;

--
-- Name: stickers; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.stickers (
    id integer NOT NULL,
    text_id character varying(100),
    power integer,
    set_name character varying(100)
);


INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (1, 'AgADspMAAnxuiUs', 1, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (2, 'AgADSpYAAvcdiEs', 5, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (3, 'AgADkKAAAjCWiEs', 15, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (4, 'AgADoZcAAleaiUs', 30, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (5, 'AgADvokAAurjkEs', 60, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (6, 'AgADe5EAAgRjiUs', 120, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');
INSERT INTO public.stickers (id, text_id, power, set_name) VALUES (7, 'AgADE4cAAkAWkUs', 240, 'spfa4702229b7bf890be31e5f5e42a502b_by_stckrRobot');

ALTER TABLE public.stickers OWNER TO practice_bot;

--
-- Name: stickers_id_seq; Type: SEQUENCE; Schema: public; Owner: practice_bot
--

CREATE SEQUENCE public.stickers_id_seq
    AS integer
    START WITH 8
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.stickers_id_seq OWNER TO practice_bot;

--
-- Name: stickers_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: practice_bot
--

ALTER SEQUENCE public.stickers_id_seq OWNED BY public.stickers.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.users (
    id bigint NOT NULL,
    username character varying(100),
    first_name character varying(100),
    is_admin boolean DEFAULT false,
    memes_enabled boolean DEFAULT true NOT NULL
);


ALTER TABLE public.users OWNER TO practice_bot;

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

--
-- Name: reminder_settings; Type: TABLE; Schema: public; Owner: practice_bot
--

CREATE TABLE public.reminder_settings (
    photo_id text,
    message text
);

INSERT INTO public.reminder_settings (photo_id, message) VALUES (NULL, NULL);

ALTER TABLE public.reminder_settings OWNER TO practice_bot;

--
-- Name: jobs id; Type: DEFAULT; Schema: public; Owner: practice_bot
--

ALTER TABLE ONLY public.jobs ALTER COLUMN id SET DEFAULT nextval('public.jobs_id_seq'::regclass);


--
-- Name: jobs_types id; Type: DEFAULT; Schema: public; Owner: practice_bot
--

ALTER TABLE ONLY public.jobs_types ALTER COLUMN id SET DEFAULT nextval('public.jobs_types_id_seq'::regclass);


--
-- Name: response_types id; Type: DEFAULT; Schema: public; Owner: practice_bot
--

ALTER TABLE ONLY public.response_types ALTER COLUMN id SET DEFAULT nextval('public.response_types_id_seq'::regclass);


--
-- Name: stickers id; Type: DEFAULT; Schema: public; Owner: practice_bot
--

ALTER TABLE ONLY public.stickers ALTER COLUMN id SET DEFAULT nextval('public.stickers_id_seq'::regclass);


--
-- Name: responses responses_pk; Type: CONSTRAINT; Schema: public; Owner: practice_bot
--

ALTER TABLE ONLY public.responses
    ADD CONSTRAINT responses_pk PRIMARY KEY (job_type, response_type);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: practice_bot
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- PostgreSQL database dump complete
--

INSERT INTO public.users (id, username, first_name, is_admin) VALUES (7066491372, 'lena_iwakurenko', 'Лена', true), (307815116, 'limonnyysok', 'Корина', true);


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
