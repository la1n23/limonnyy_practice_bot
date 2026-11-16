CREATE TABLE public.comment_prompts (
    chat_id    bigint NOT NULL,
    message_id bigint NOT NULL,
    user_id    bigint NOT NULL,
    job_id     integer NOT NULL,
    day        integer NOT NULL,
    created    timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (chat_id, message_id)
);

CREATE TABLE public.jobs_comments (
    user_id bigint NOT NULL,
    job_id  integer NOT NULL,
    day     integer NOT NULL,
    text    text NOT NULL,
    created timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, job_id, day)
);
