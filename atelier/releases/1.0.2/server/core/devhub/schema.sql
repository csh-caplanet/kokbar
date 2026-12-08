-- devhub SQLite 스키마 — 정본. 바꾸면 db.py 의 SCHEMA_VERSION 을 올리고 MIGRATIONS 에 옮기는 SQL 을 더한다.
-- 모든 변경은 events 원장 한 줄 + 조회 표 갱신을 **같은 트랜잭션**으로 한다.
-- 시간은 전부 UTC ISO('2026-09-30T06:38:00Z'). 화면 · md 에는 로컬 시각으로 바꿔 보인다.

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- 원장 — seq 가 SSE id 이고 세션 커서다. data 는 그 변경을 다시 적용할 수 있을 만큼 담는다.
CREATE TABLE IF NOT EXISTS events (
    seq      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       TEXT NOT NULL,
    board    TEXT,
    type     TEXT NOT NULL,
    actor    TEXT,
    ref_type TEXT,
    ref_id   TEXT,
    data     TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS events_type ON events(type, seq);

CREATE TABLE IF NOT EXISTS asks (
    id          TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT '요청',
    kind_guess  INTEGER NOT NULL DEFAULT 0,
    status      TEXT NOT NULL DEFAULT 'open',      -- open · claimed · done · cancelled
    text        TEXT NOT NULL,
    request     TEXT NOT NULL DEFAULT '',
    url         TEXT NOT NULL DEFAULT '',
    screen      TEXT NOT NULL DEFAULT '',
    width       TEXT NOT NULL DEFAULT '',
    selected    TEXT NOT NULL DEFAULT '',
    pins        TEXT NOT NULL DEFAULT '[]',
    board       TEXT,
    card_id     TEXT,
    claimed_by  TEXT,
    claimed_at  TEXT,
    done_at     TEXT,
    result      TEXT NOT NULL DEFAULT '',
    source      TEXT NOT NULL DEFAULT 'kokbar'
);
CREATE INDEX IF NOT EXISTS asks_status_kind ON asks(status, kind);
CREATE INDEX IF NOT EXISTS asks_created ON asks(created_at);
CREATE INDEX IF NOT EXISTS asks_card ON asks(board, card_id);

CREATE TABLE IF NOT EXISTS ask_images (
    ask_id TEXT NOT NULL,
    n      INTEGER NOT NULL,
    path   TEXT NOT NULL,
    mime   TEXT NOT NULL DEFAULT '',
    bytes  INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (ask_id, n)
);

-- 세션의 말 (옛 notes.jsonl). kind: 진행 · 완료 · 질문
CREATE TABLE IF NOT EXISTS replies (
    id      TEXT PRIMARY KEY,
    ts      TEXT NOT NULL,
    ask_id  TEXT,
    card_id TEXT,
    board   TEXT,
    kind    TEXT NOT NULL DEFAULT '진행',
    actor   TEXT,
    text    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS replies_ask ON replies(ask_id);
CREATE INDEX IF NOT EXISTS replies_ts ON replies(ts);

-- 세션 커서 — kb watch / wait 가 어디까지 봤나
CREATE TABLE IF NOT EXISTS consumers (
    name      TEXT PRIMARY KEY,
    last_seq  INTEGER NOT NULL DEFAULT 0,
    last_seen TEXT
);

CREATE TABLE IF NOT EXISTS boards (
    id          TEXT PRIMARY KEY,
    title       TEXT,
    source_path TEXT,
    etag        TEXT,
    imported_at TEXT
);

CREATE TABLE IF NOT EXISTS cards (
    board      TEXT NOT NULL,
    id         TEXT NOT NULL,
    hash       TEXT NOT NULL,
    json       TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (board, id)
);

CREATE TABLE IF NOT EXISTS card_state (
    board   TEXT NOT NULL,
    card_id TEXT NOT NULL,
    state   TEXT NOT NULL,
    by      TEXT,
    at      TEXT,
    note    TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (board, card_id)
);

CREATE TABLE IF NOT EXISTS proposals (
    board   TEXT NOT NULL,
    card_id TEXT NOT NULL,
    json    TEXT NOT NULL,
    chosen  TEXT,
    by      TEXT,
    at      TEXT,
    PRIMARY KEY (board, card_id)
);

CREATE TABLE IF NOT EXISTS votes (
    board   TEXT NOT NULL,
    card_id TEXT NOT NULL,
    voter   TEXT NOT NULL,
    pick    TEXT,
    why     TEXT NOT NULL DEFAULT '',
    at      TEXT,
    PRIMARY KEY (board, card_id, voter, at)
);

CREATE VIEW IF NOT EXISTS v_open_asks AS
    SELECT * FROM asks WHERE status IN ('open', 'claimed') ORDER BY created_at;

CREATE VIEW IF NOT EXISTS v_daily AS
    SELECT substr(created_at, 1, 10) AS day, kind,
           count(*) AS total,
           sum(status IN ('open', 'claimed')) AS open
      FROM asks GROUP BY day, kind;

CREATE VIEW IF NOT EXISTS v_card_board AS
    SELECT c.board, c.id, c.json, s.state, s.by, s.at, s.note, p.chosen
      FROM cards c
      LEFT JOIN card_state s ON s.board = c.board AND s.card_id = c.id
      LEFT JOIN proposals p  ON p.board = c.board AND p.card_id = c.id;

-- 검증 장부 (스키마 2, 2026-11-04) — 브랜치의 작업 n번 · 그 작업의 테스트 기록. json 에 칸 전부, 나머지 열은 찾기용.
CREATE TABLE IF NOT EXISTS work_items (
    board      TEXT NOT NULL,
    id         TEXT NOT NULL,          -- '<브랜치>#<n>'
    branch     TEXT NOT NULL,
    n          INTEGER NOT NULL,
    json       TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (board, id)
);
CREATE INDEX IF NOT EXISTS work_items_branch ON work_items(board, branch, n);

CREATE TABLE IF NOT EXISTS test_runs (
    id         TEXT PRIMARY KEY,
    board      TEXT NOT NULL,
    item_id    TEXT NOT NULL,
    kind       TEXT NOT NULL,
    result     TEXT NOT NULL,
    json       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS test_runs_item ON test_runs(board, item_id, created_at);

-- 연동 (스키마 3, 2026-12-04) — 콕바 ↔ Atelier.
-- link_outbox: 콕바 수신기로 넘길 것의 대기열. 실패하면 tries+1 · next_at = 지금 + 1·2·4…60초. 끝나면 done=1 (지우지 않는다)
CREATE TABLE IF NOT EXISTS link_outbox (
    id         TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    body       TEXT NOT NULL DEFAULT '{}',
    tries      INTEGER NOT NULL DEFAULT 0,
    next_at    TEXT NOT NULL,
    done       INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    done_at    TEXT,
    last_error TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS link_outbox_due ON link_outbox(done, next_at);

-- ask_links: Atelier 문의 id ↔ 콕바 문의 id ↔ 카드 id (한쪽만 있어도 된다. 보드 안에서 각 문의 id 는 한 줄에만)
CREATE TABLE IF NOT EXISTS ask_links (
    id          TEXT PRIMARY KEY,
    board       TEXT NOT NULL,
    atelier_ask TEXT,
    kokbar_ask  TEXT,
    card_id     TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ask_links_atelier ON ask_links(board, atelier_ask) WHERE atelier_ask IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ask_links_kokbar ON ask_links(board, kokbar_ask) WHERE kokbar_ask IS NOT NULL;
CREATE INDEX IF NOT EXISTS ask_links_card ON ask_links(board, card_id);
