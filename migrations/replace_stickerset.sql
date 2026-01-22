-- Migration: Replace sticker set with new 7-duration set (1, 5, 15, 30, 60, 120, 240 min)
-- Run: docker exec -i limonnyy_practice_bot-postgres-1 psql -U postgres -d postgres < migrations/replace_stickerset.sql

DELETE FROM public.stickers;

INSERT INTO public.stickers (text_id, power, set_name) VALUES ('CAACAgIAAxkBAAEQTmppcqHdF1yZd2NbydFN9uy2iKmYWAACspMAAnxuiUtZhY91ydG6EjgE', 1, 'limon');
INSERT INTO public.stickers (text_id, power, set_name) VALUES ('CAACAgIAAxkBAAEQTnBpcqJTw0oYDAWmZN_mRBmbC78R9wACSpYAAvcdiEvE7-3Y0eXG0TgE', 5, 'limon');
INSERT INTO public.stickers (text_id, power, set_name) VALUES ('CAACAgIAAxkBAAEQTnBpcqJTw0oYDAWmZN_mRBmbC78R9wACSpYAAvcdiEvE7-3Y0eXG0TgE', 15, 'limon');
INSERT INTO public.stickers (text_id, power, set_name) VALUES ('CAACAgIAAxkBAAEQTnRpcqJafvwc20YlDs1iGMCUri23OgACkKAAAjCWiEvbdw90rMFTPTgE', 30, 'limon');
INSERT INTO public.stickers (text_id, power, set_name) VALUES ('CAACAgIAAxkBAAEQTnZpcqJdbN97iCC-c6_3KdegpwTC-AACoZcAAleaiUsbVLK33BD5KzgE', 60, 'limon');
INSERT INTO public.stickers (text_id, power, set_name) VALUES ('CAACAgIAAxkBAAEQTnhpcqJfzlUpspaxbbPbpSEBxWDwHgACvokAAurjkEushcQrcWsH0jgE', 120, 'limon');
INSERT INTO public.stickers (text_id, power, set_name) VALUES ('CAACAgIAAxkBAAEQTnppcqJi1AE5Q-kBQTYDO3Xl0T9VlwACe5EAAgRjiUsPkI-3MWkjaDgE', 240, 'limon');
