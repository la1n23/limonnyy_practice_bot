CREATE TABLE IF NOT EXISTS mute_votes (
    chat_id bigint NOT NULL,
    target_id bigint NOT NULL,
    voter_id bigint NOT NULL,
    PRIMARY KEY (chat_id, target_id, voter_id)
);
