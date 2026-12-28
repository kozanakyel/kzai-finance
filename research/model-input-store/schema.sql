-- A database of its own, not a table in `kzai`: there the role behind the API gets SELECT on every new
-- table by default, and a role that may read all data reads every schema. Neither can connect here.
-- Run once, as the owner:
--   CREATE DATABASE kzai_inputs;
--   REVOKE CONNECT, TEMPORARY ON DATABASE kzai_inputs FROM PUBLIC;

CREATE TABLE text_part (
    sha256   text PRIMARY KEY,                 -- of the raw bytes, before compression
    n_bytes  integer NOT NULL,
    data     bytea   NOT NULL                  -- zlib
);
ALTER TABLE text_part ALTER COLUMN data SET STORAGE EXTERNAL;   -- already compressed

CREATE TABLE model_request (
    call_id             uuid    NOT NULL,      -- one person's decision
    seq                 integer NOT NULL,      -- 1, 2, 3 ... in the order sent
    -- whose request it is
    run_id              uuid,                  -- crowd_runs.run_id
    experiment_id       text,                  -- null for the live crowd
    arm                 text,
    population_id       text    NOT NULL,
    persona_code        text    NOT NULL,
    symbol              text    NOT NULL,
    simulation_date     date    NOT NULL,
    task                text    NOT NULL,
    prompt_version      text    NOT NULL,
    code_version        text    NOT NULL,      -- git commit of the image
    input_hash          text    NOT NULL,      -- as in persona_days.input_hash
    -- what was sent
    kind                text    NOT NULL CHECK (kind IN ('first', 'tool_turn', 'repair', 'retry', 'backup')),
    host                text    NOT NULL,
    path                text    NOT NULL,
    model_asked         text,
    settings            jsonb,                 -- everything in the body except system, messages and tools
    body_sha256         text    NOT NULL,
    body_bytes          integer NOT NULL,
    body_parts          text[],                -- text_part hashes in order; null when not kept
    system_sha256       text,
    first_user_sha256   text,
    -- what came back
    status              integer,               -- null: no answer arrived
    model_answered      text,
    provider_request_id text,
    answer_sha256       text,
    answer_parts        text[],
    sent_at             timestamptz NOT NULL,
    finished_at         timestamptz,
    -- stored; withheld (a secret was found, only hashes kept); deleted (on request, hashes stay)
    content             text    NOT NULL DEFAULT 'stored' CHECK (content IN ('stored', 'withheld', 'deleted')),
    content_note        text    NOT NULL DEFAULT '',
    PRIMARY KEY (call_id, seq),
    CHECK ((content = 'stored') = (body_parts IS NOT NULL))
);
CREATE INDEX ix_model_request_run ON model_request (run_id);
CREATE INDEX ix_model_request_person ON model_request (population_id, persona_code, simulation_date);
CREATE INDEX ix_model_request_experiment ON model_request (experiment_id, arm) WHERE experiment_id IS NOT NULL;
