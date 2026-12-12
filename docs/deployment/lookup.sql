-- psycopg 參數為 site、camera、t0、t1。呼叫端先檢查存取範圍與 t0 < t1。
SELECT stream_epoch, seq, begin_at, end_at, object_key, codec_rev, sha256
FROM segment
WHERE site_id = %(site)s AND camera_id = %(camera)s
  AND begin_at > %(t0)s::timestamptz - interval '8 seconds'
  AND begin_at < %(t1)s::timestamptz
  AND end_at > %(t0)s::timestamptz
ORDER BY begin_at, stream_epoch, seq;
