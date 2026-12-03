-- Ads and quality pass (MOT-182, MOT-184).
-- shot.sound: sound effects placed in the shot, a JSON list of {kind, at, gain_db}; mixed under the music by mb finish.
-- take_check: what the automatic take check saw in one clip version (people, faces, animals, drift from the plate)
-- and the flags it raised. accepted = 1 when the creator approved the take knowing the flags.

ALTER TABLE shot ADD COLUMN sound TEXT NOT NULL DEFAULT '[]';

CREATE TABLE take_check (
    asset_id   TEXT PRIMARY KEY REFERENCES asset_version(id) ON DELETE CASCADE,
    shot_id    TEXT NOT NULL REFERENCES shot(id) ON DELETE CASCADE,
    checked_at TEXT NOT NULL,
    facts      TEXT NOT NULL DEFAULT '{}',
    flags      TEXT NOT NULL DEFAULT '[]',
    accepted   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX take_check_shot ON take_check(shot_id);

-- Visual review consent (asked separately from text assistance): with visual = 1 the crew may look at this
-- project's plates and frames from its takes, to review them. Off unless the creator says yes.
ALTER TABLE project_assist ADD COLUMN visual INTEGER NOT NULL DEFAULT 0;
ALTER TABLE project_assist ADD COLUMN visual_at TEXT;
ALTER TABLE project_assist ADD COLUMN visual_note TEXT NOT NULL DEFAULT '';
