-- 在獨立的空白測試資料庫執行，所有時間均為校時後 UTC。
-- 測試固定涵蓋兩天。正式部署應先建立下一日分區，另設入口去重與版本紀錄。
CREATE TABLE segment (
    site_id integer NOT NULL,
    camera_id integer NOT NULL,
    stream_epoch bigint NOT NULL,
    seq bigint NOT NULL,
    begin_at timestamptz NOT NULL,
    end_at timestamptz NOT NULL,
    object_key text NOT NULL,
    codec_rev integer NOT NULL,
    sha256 bytea NOT NULL CHECK (octet_length(sha256) = 32),
    CHECK (end_at > begin_at AND end_at <= begin_at + interval '8 seconds'),
    PRIMARY KEY (site_id, camera_id, begin_at, stream_epoch, seq)
) PARTITION BY RANGE (begin_at);
CREATE TABLE seg_d1 PARTITION OF segment
    FOR VALUES FROM ('2026-01-01 00:00:00+00') TO ('2026-01-02 00:00:00+00');
CREATE TABLE seg_d2 PARTITION OF segment
    FOR VALUES FROM ('2026-01-02 00:00:00+00') TO ('2026-01-03 00:00:00+00');

-- 寫入端的唯一鍵獨立於媒體時間，重送即使跨分區也只接受一次。
CREATE TABLE ingest_key (
    site_id integer NOT NULL, camera_id integer NOT NULL,
    stream_epoch bigint NOT NULL, seq bigint NOT NULL,
    begin_at timestamptz NOT NULL, sha256 bytea NOT NULL,
    PRIMARY KEY (site_id, camera_id, stream_epoch, seq)
);
