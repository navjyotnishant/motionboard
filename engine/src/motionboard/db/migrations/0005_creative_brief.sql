-- Feature 004: creative briefing and discovery. See specs/004-creative-briefing/data-model.md
-- Versioned creative brief, the discovery conversation, project consent for assisted calls, concept sets.
-- Additive, except critique: its CHECKs gain one stage and one role, which SQLite can only do by a rebuild.

CREATE TABLE creative_brief (
    id           TEXT PRIMARY KEY,
    project_id   TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    version      INTEGER NOT NULL CHECK (version >= 1),
    status       TEXT NOT NULL CHECK (status IN ('draft', 'in_review', 'approved', 'superseded')),
    body         TEXT NOT NULL DEFAULT '{}',
    note         TEXT NOT NULL DEFAULT '',
    based_on     TEXT REFERENCES creative_brief(id) ON DELETE SET NULL,
    changes      TEXT NOT NULL DEFAULT '{}',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    created_via  TEXT NOT NULL DEFAULT 'chat' CHECK (created_via IN ('chat', 'studio')),
    approved_at  TEXT,
    approved_via TEXT CHECK (approved_via IN ('chat', 'studio')),
    UNIQUE (project_id, version)
);
CREATE UNIQUE INDEX creative_brief_one_approved ON creative_brief(project_id) WHERE status = 'approved';
CREATE UNIQUE INDEX creative_brief_one_open ON creative_brief(project_id) WHERE status IN ('draft', 'in_review');

CREATE TABLE brief_turn (
    id         TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    seq        INTEGER NOT NULL,
    speaker    TEXT NOT NULL CHECK (speaker IN ('creator', 'motionboard')),
    kind       TEXT NOT NULL CHECK (kind IN ('question', 'answer', 'skip', 'proposal', 'note', 'explore', 'challenge')),
    topic      TEXT NOT NULL DEFAULT 'other'
               CHECK (topic IN ('intent', 'emotion', 'story', 'visual', 'audience', 'boundaries', 'concepts', 'other')),
    text       TEXT NOT NULL DEFAULT '',
    questions  TEXT NOT NULL DEFAULT '[]',
    proposals  TEXT NOT NULL DEFAULT '[]',
    reply_to   INTEGER,
    model      TEXT,
    surface    TEXT NOT NULL DEFAULT 'chat' CHECK (surface IN ('chat', 'studio')),
    created_at TEXT NOT NULL,
    UNIQUE (project_id, seq)
);
CREATE UNIQUE INDEX brief_turn_one_reply ON brief_turn(project_id, reply_to) WHERE reply_to IS NOT NULL;

CREATE TABLE project_assist (
    project_id  TEXT PRIMARY KEY REFERENCES project(id) ON DELETE CASCADE,
    assist      TEXT NOT NULL DEFAULT 'not_asked' CHECK (assist IN ('not_asked', 'allowed', 'declined')),
    paused      INTEGER NOT NULL DEFAULT 0,
    allowed_at  TEXT,
    allowed_via TEXT CHECK (allowed_via IN ('chat', 'studio')),
    note        TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL
);

CREATE TABLE concept_set (
    id                   TEXT PRIMARY KEY,
    project_id           TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    brief_id             TEXT REFERENCES creative_brief(id) ON DELETE SET NULL,
    distinct_ok          INTEGER NOT NULL DEFAULT 1,
    notes                TEXT NOT NULL DEFAULT '[]',
    recommendation       TEXT NOT NULL DEFAULT '{}',
    recommendation_state TEXT NOT NULL DEFAULT 'proposed'
                         CHECK (recommendation_state IN ('proposed', 'accepted', 'rejected')),
    reject_reason        TEXT NOT NULL DEFAULT '',
    forced               INTEGER NOT NULL DEFAULT 0,
    created_at           TEXT NOT NULL
);
CREATE INDEX concept_set_by_project ON concept_set(project_id, created_at);

ALTER TABLE concept ADD COLUMN body TEXT NOT NULL DEFAULT '{}';
ALTER TABLE concept ADD COLUMN status TEXT NOT NULL DEFAULT 'explored'
    CHECK (status IN ('explored', 'shortlisted', 'rejected', 'selected'));
ALTER TABLE concept ADD COLUMN parents TEXT NOT NULL DEFAULT '[]';
ALTER TABLE concept ADD COLUMN set_id TEXT REFERENCES concept_set(id) ON DELETE SET NULL;
ALTER TABLE concept ADD COLUMN origin TEXT NOT NULL DEFAULT 'brainstorm'
    CHECK (origin IN ('brainstorm', 'brief', 'combined', 'alternative', 'creator'));
ALTER TABLE concept ADD COLUMN reject_reason TEXT NOT NULL DEFAULT '';
ALTER TABLE concept ADD COLUMN created_at TEXT;
UPDATE concept SET status = 'selected' WHERE chosen = 1;

ALTER TABLE art_direction ADD COLUMN brief_id TEXT REFERENCES creative_brief(id) ON DELETE SET NULL;

-- critique: stage gains 'brief', role gains 'creative_developer'. Same 12 columns in the same order, same keys,
-- every row copied with its id. Nothing references critique, so the drop and rename break no reference.
CREATE TABLE critique_new (
    id               TEXT PRIMARY KEY,
    project_id       TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    stage            TEXT NOT NULL CHECK (stage IN ('concept', 'art_direction', 'plate', 'rough_cut', 'brief')),
    role             TEXT NOT NULL CHECK (role IN ('director', 'production_designer', 'cinematographer', 'editor',
                                                   'emotion_editor', 'creator', 'creative_developer')),
    verdict          TEXT NOT NULL CHECK (verdict IN ('ready', 'revise', 'blocked')),
    summary          TEXT NOT NULL DEFAULT '',
    findings         TEXT NOT NULL DEFAULT '[]',
    checked          TEXT NOT NULL DEFAULT '[]',
    not_checked      TEXT NOT NULL DEFAULT '[]',
    art_direction_id TEXT REFERENCES art_direction(id) ON DELETE SET NULL,
    created_at       TEXT NOT NULL,
    resolved_at      TEXT
);
INSERT INTO critique_new (id, project_id, stage, role, verdict, summary, findings, checked, not_checked,
                          art_direction_id, created_at, resolved_at)
SELECT id, project_id, stage, role, verdict, summary, findings, checked, not_checked,
       art_direction_id, created_at, resolved_at
FROM critique;
DROP TABLE critique;
ALTER TABLE critique_new RENAME TO critique;
CREATE INDEX critique_by_project ON critique(project_id, stage, created_at);
