-- Postings that do not say where the work happens were stored as 'onsite'.
--
-- Apply this before deploying the code that writes or filters on the value.
-- Nothing else may go in this file: a new enum value cannot be used in the
-- transaction that adds it.
alter type public.workplace_type add value if not exists 'unspecified';
