-- Create tables

-- Create table for plus_data

CREATE TABLE plus_data (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    plus_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes on user_id, chat_id, and message_id

CREATE INDEX idx_plus_data_user_id ON plus_data (user_id);
CREATE INDEX idx_plus_data_chat_id ON plus_data (chat_id);
CREATE INDEX idx_plus_data_message_id ON plus_data (message_id);

-- Create unique constraint on user_id, chat_id, and message_id

ALTER TABLE plus_data
ADD CONSTRAINT uc_plus_data_user_id_chat_id_message_id UNIQUE (user_id, chat_id, message_id);


CREATE TABLE users (
    id VARCHAR(255) PRIMARY KEY,
    username VARCHAR(255) NOT NULL,
    first_name VARCHAR(255) NOT NULL,
    is_admin BOOLEAN NOT NULL DEFAULT FALSE
);
INSert INTO users (id, username, first_name, is_admin) VALUES ('7066491372', 'lena_iwakurenko', 'Лена', true), ('307815116', 'limonnyysok', 'Корина', true);

CREATE TABLE jobs_types (
    id SERIAL PRIMARY KEY,
    type VARCHAR(255) NOT NULL
);

CREATE TABLE jobs (
    id SERIAL PRIMARY KEY,
    type INTEGER NOT NULL REFERENCES jobs_types(id),
    created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    chat_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL
);

CREATE TABLE jobs_updates (
    id SERIAL PRIMARY KEY,
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    user_id VARCHAR(255) NOT NULL REFERENCES users(id),
    created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    power INTEGER NOT NULL
);

CREATE TABLE stickers (
    id SERIAL PRIMARY KEY,
    power INTEGER NOT NULL
);

CREATE TABLE post_templates (
    id SERIAL PRIMARY KEY,
    job_type INTEGER NOT NULL REFERENCES jobs_types(id),
    photo_id VARCHAR(255),
    caption TEXT
);

CREATE TABLE responses (
    id SERIAL PRIMARY KEY,
    job_type INTEGER NOT NULL REFERENCES jobs_types(id),
    response_type INTEGER NOT NULL,
    phrase TEXT NOT NULL
);

CREATE TABLE chats (
    id SERIAL PRIMARY KEY,
    jobs_type INTEGER NOT NULL REFERENCES jobs_types(id)
);

CREATE TABLE chats_connection (
    parent INTEGER NOT NULL REFERENCES chats(id),
    child INTEGER NOT NULL REFERENCES chats(id),
    PRIMARY KEY (parent, child)
);

CREATE TABLE response_types (
    id SERIAL PRIMARY KEY,
    type VARCHAR(255) NOT NULL
);

INSERT INTO response_types (type) VALUES ('response_type_1'), ('response_type_2');
-- Create indexes

CREATE INDEX idx_jobs_type ON jobs (type);
CREATE INDEX idx_jobs_updates_job_id ON jobs_updates (job_id);
CREATE INDEX idx_jobs_updates_user_id ON jobs_updates (user_id);
CREATE INDEX idx_stickers_id ON stickers (id);
CREATE INDEX idx_post_templates_job_type ON post_templates (job_type);
CREATE INDEX idx_responses_job_type ON responses (job_type);
CREATE INDEX idx_responses_response_type ON responses (response_type);

-- Insert sample data

INSERT INTO jobs_types (type) VALUES ('type1'), ('type2'), ('type3');

INSERT INTO stickers (id, power) VALUES (1, 15), (2, 30), (3, 45);

INSERT INTO post_templates (job_type, photo_id, caption) 
VALUES 
    (1, 'photo1', 'Caption 1'),
    (2, 'photo2', 'Caption 2'),
    (3, 'photo3', 'Caption 3');


INSERT INTO responses (job_type, response_type, phrase) 
VALUES 
    (1, 1, 'Response 1'),
    (1, 2, 'Response 2'),
    (2, 1, 'Response 3'),
    (2, 2, 'Response 4'),
    (3, 1, 'Response 5'),
    (3, 2, 'Response 6');