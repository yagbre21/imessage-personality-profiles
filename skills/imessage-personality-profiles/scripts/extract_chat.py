#!/usr/bin/env python3
"""
Extract one iMessage chat into analysis-ready artifacts for personality profiling.

Usage:
  python3 extract_chat.py "<chat name>"            # by display name (fuzzy)
  python3 extract_chat.py --chat-id 73             # by exact chat ROWID
  python3 extract_chat.py --list "Squad"           # list matching chats and exit
  python3 extract_chat.py "<chat name>" --max-chunks 24 --self-name Me

Outputs (under /tmp/imessage_profiles/<slug>/):
  stats.txt            human-readable per-person hard statistics (full corpus)
  chunks/chunk_NN.txt  chronological transcript slices for the sweep agents
  manifest.json        {title, slug, people, chunks, stats_path, outdir, n_messages, span}
  profiles_workflow.js ready-to-run Workflow script (people + chunk paths baked in)

Reads the Messages DB read-only. Requires Full Disk Access for the terminal.
"""
import sqlite3, os, glob, re, datetime, json, collections, sys, argparse, html

HOME = os.path.expanduser("~")
DB = f"{HOME}/Library/Messages/chat.db"
APPLE_EPOCH = datetime.datetime(2001, 1, 1, tzinfo=datetime.timezone.utc)
LOCAL_TZ = datetime.datetime.now().astimezone().tzinfo

EMOJI_RE = re.compile("[" "\U0001F300-\U0001FAFF" "\U00002600-\U000027BF"
    "\U0001F1E6-\U0001F1FF" "\U00002190-\U000021FF" "\U00002B00-\U00002BFF"
    "\U0000FE00-\U0000FE0F" "\U0001F000-\U0001F0FF" "]", flags=re.UNICODE)
TAPBACK_RE = re.compile(r'^(Reacted|Loved|Liked|Laughed at|Emphasized|Questioned|Disliked|Removed a heart from|Removed a like from)\b')
URL_RE = re.compile(r'https?://\S+')
STOP = set("the a an and or but to of in on at for is it i you he she we they me my your his her our their this that with as be are was were have has had do does did not no so if then than just like get got im youre dont cant thats will would can could should about up out what when who how why link preview image images video audio attachment".split())


def apple_to_dt(val):
    if val is None:
        return None
    secs = val / 1e9 if val > 1e11 else val
    return (APPLE_EPOCH + datetime.timedelta(seconds=secs)).astimezone(LOCAL_TZ)


def norm_phone(p):
    if not p:
        return p
    d = re.sub(r'\D', '', p)
    if len(d) == 11 and d.startswith('1'):
        d = d[1:]
    return d[-10:] if len(d) >= 10 else d


def decode_ab(data):
    """Decode an iMessage attributedBody (Apple typedstream) to its plain text."""
    if not data:
        return None
    idx = data.find(b'NSString')
    if idx == -1:
        return None
    p = data.find(b'\x2b', idx)
    if p == -1:
        return None
    p += 1
    if p >= len(data):
        return None
    ln = data[p]; p += 1
    if ln == 0x81:
        ln = int.from_bytes(data[p:p+2], 'little'); p += 2
    elif ln == 0x82:
        ln = int.from_bytes(data[p:p+4], 'little'); p += 4
    return data[p:p+ln].decode('utf-8', errors='replace')


def build_name_map():
    """phone/email -> first name, from all local AddressBook sources."""
    nm = {}
    for ab in glob.glob(f"{HOME}/Library/Application Support/AddressBook/Sources/*/AddressBook-v22.abcddb"):
        try:
            c = sqlite3.connect(f"file:{ab}?mode=ro", uri=True); cu = c.cursor()
            cu.execute("SELECT r.ZFIRSTNAME, r.ZLASTNAME, p.ZFULLNUMBER FROM ZABCDRECORD r "
                       "JOIN ZABCDPHONENUMBER p ON p.ZOWNER=r.Z_PK WHERE p.ZFULLNUMBER IS NOT NULL")
            for fn, ln_, num in cu.fetchall():
                if fn:
                    nm[norm_phone(num)] = fn.strip()
            cu.execute("SELECT r.ZFIRSTNAME, r.ZLASTNAME, e.ZADDRESS FROM ZABCDRECORD r "
                       "JOIN ZABCDEMAILADDRESS e ON e.ZOWNER=r.Z_PK WHERE e.ZADDRESS IS NOT NULL")
            for fn, ln_, addr in cu.fetchall():
                if fn:
                    nm[addr.lower()] = fn.strip()
            c.close()
        except Exception:
            pass
    return nm


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '_', s.lower()).strip('_')[:40] or "chat"


def find_chats(con, name=None, chat_id=None):
    cur = con.cursor()
    if chat_id is not None:
        cur.execute("SELECT ROWID, chat_identifier, display_name, group_id FROM chat WHERE ROWID=?", (chat_id,))
    else:
        cur.execute("SELECT ROWID, chat_identifier, display_name, group_id FROM chat "
                    "WHERE display_name LIKE ? OR chat_identifier LIKE ?", (f"%{name}%", f"%{name}%"))
    return cur.fetchall()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name", nargs="?", help="Chat display name (fuzzy match)")
    ap.add_argument("--chat-id", type=int, help="Exact chat ROWID")
    ap.add_argument("--list", dest="list_q", help="List chats matching a query and exit")
    ap.add_argument("--max-chunks", type=int, default=24,
                    help="Max sweep chunks. Caps agent fan-out and cost; 24 keeps even a multi-year "
                         "chat to about two concurrency waves. Raise for very large chats.")
    ap.add_argument("--self-name", default="Me", help="Label for the device owner (default: Me)")
    args = ap.parse_args()

    if not os.path.exists(DB):
        sys.exit("ERROR: Messages DB not found. This must run on the Mac with Messages.")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()

    if args.list_q:
        for row in find_chats(con, name=args.list_q):
            cid = cur.execute("SELECT count(*) FROM chat_message_join WHERE chat_id=?", (row[0],)).fetchone()[0]
            print(f"  ROWID={row[0]:<6} msgs={cid:<7} name={row[2]!r} id={row[1]!r}")
        return

    if not args.name and args.chat_id is None:
        sys.exit("Provide a chat name, --chat-id, or --list <query>.")

    matches = find_chats(con, name=args.name, chat_id=args.chat_id)
    if not matches:
        sys.exit(f"No chat matches {args.name or args.chat_id!r}. Try --list to search.")

    # Group matched rows by group_id (renamed/recreated groups share identity).
    # If several distinct groups match by name, ask the caller to disambiguate.
    groups = collections.defaultdict(list)
    for row in matches:
        groups[row[3] or f"solo_{row[0]}"].append(row)
    if len(groups) > 1 and args.chat_id is None:
        print("Multiple distinct chats match. Re-run with --chat-id <ROWID>:")
        for row in matches:
            n = cur.execute("SELECT count(*) FROM chat_message_join WHERE chat_id=?", (row[0],)).fetchone()[0]
            print(f"  ROWID={row[0]:<6} msgs={n:<7} name={row[2]!r}")
        sys.exit(0)

    chat_rows = next(iter(groups.values()))
    chat_ids = [r[0] for r in chat_rows]
    title = chat_rows[0][2] or chat_rows[0][1] or "Chat"
    slug = slugify(title)
    outdir = f"/tmp/imessage_profiles/{slug}"
    chunkdir = f"{outdir}/chunks"
    os.makedirs(chunkdir, exist_ok=True)

    name_map = build_name_map()
    placeholders = ",".join("?" * len(chat_ids))

    # participants
    cur.execute(f"SELECT DISTINCT h.id FROM chat_handle_join chj JOIN handle h ON h.ROWID=chj.handle_id "
                f"WHERE chj.chat_id IN ({placeholders})", chat_ids)
    handles = [r[0] for r in cur.fetchall()]

    def label(handle):
        if not handle:
            return None
        if '@' in handle:
            return name_map.get(handle.lower(), handle)
        return name_map.get(norm_phone(handle), handle)

    # attachments (kind per message)
    att = {}
    cur.execute(f"SELECT cmj.message_id, a.mime_type, a.transfer_name FROM chat_message_join cmj "
                f"JOIN message_attachment_join maj ON maj.message_id=cmj.message_id "
                f"JOIN attachment a ON a.ROWID=maj.attachment_id WHERE cmj.chat_id IN ({placeholders})", chat_ids)
    for mid, mime, tname in cur.fetchall():
        s = ((mime or '') + ' ' + (tname or '')).lower()
        kind = ('image' if ('image' in s or any(x in s for x in ['.jpeg', '.jpg', '.png', '.heic', '.gif']))
                else 'video' if ('video' in s or '.mov' in s or '.mp4' in s)
                else 'audio' if ('audio' in s or '.caf' in s)
                else 'link-preview' if ('pluginpayload' in s or 'url' in s)
                else 'attachment')
        att.setdefault(mid, set()).add(kind)

    # messages (de-duplicated across chat rows by message ROWID)
    cur.execute(f"SELECT DISTINCT m.ROWID, m.date, m.is_from_me, h.id, m.text, m.attributedBody "
                f"FROM chat_message_join cmj JOIN message m ON m.ROWID=cmj.message_id "
                f"LEFT JOIN handle h ON h.ROWID=m.handle_id WHERE cmj.chat_id IN ({placeholders})", chat_ids)
    raw = cur.fetchall()
    con.close()

    msgs = []  # (dt, who, body)
    for mid, date, is_me, handle, text, ab in raw:
        dt = apple_to_dt(date)
        body = text if (text and text.strip()) else decode_ab(ab)
        if body:
            body = body.replace('￼', '').strip()
        kinds = att.get(mid)
        tag = "[" + "+".join(sorted(kinds)) + "]" if kinds else ""
        if not body and tag:
            body = tag
        elif body and tag:
            body = body + " " + tag
        if not body:
            continue
        who = args.self_name if is_me else (label(handle) or "Unknown")
        msgs.append((dt or apple_to_dt(date), who, body))
    msgs.sort(key=lambda x: (x[0] or APPLE_EPOCH))

    people = [args.self_name] + sorted({label(h) for h in handles if label(h)})
    people = list(dict.fromkeys(people))  # de-dupe, preserve order

    # ---- stats ----
    stats = {p: {'count': 0, 'chars': 0, 'emoji': 0, 'emoji_c': collections.Counter(),
                 'words': collections.Counter(), 'hours': collections.Counter(), 'links': 0,
                 'questions': 0, 'tapbacks': 0, 'inits': 0, 'first': None, 'last': None, 'days': set()}
             for p in people}
    last_dt = None
    GAP = datetime.timedelta(hours=2)  # 2h+ of silence reliably marks a new conversation in a casual group chat; used to count who restarts the thread
    for dt, who, body in msgs:
        if who not in stats:
            last_dt = dt; continue
        s = stats[who]; s['count'] += 1
        tap = bool(TAPBACK_RE.match(body))
        if tap:
            s['tapbacks'] += 1
        txt = URL_RE.sub('', body)
        if not tap:
            s['chars'] += len(txt)
            em = EMOJI_RE.findall(body); s['emoji'] += len(em)
            for e in em:
                s['emoji_c'][e] += 1
            for w in re.findall(r"[a-zA-Z']{3,}", txt.lower()):
                if w not in STOP:
                    s['words'][w] += 1
        if URL_RE.search(body):
            s['links'] += 1
        if body.rstrip().endswith('?'):
            s['questions'] += 1
        if dt:
            s['hours'][dt.hour] += 1; s['days'].add(dt.date())
            if s['first'] is None or dt < s['first']:
                s['first'] = dt
            if s['last'] is None or dt > s['last']:
                s['last'] = dt
        if last_dt is None or (dt and dt - last_dt > GAP):
            s['inits'] += 1
        last_dt = dt

    total = sum(stats[p]['count'] for p in people) or 1
    lines = []
    active_people = [p for p in people if stats[p]['count'] > 0]
    for p in active_people:
        s = stats[p]; c = s['count']
        avg = s['chars'] / max(1, c - s['tapbacks'])
        nd = len(s['days'])
        tope = " ".join(f"{e}x{n}" for e, n in s['emoji_c'].most_common(8))
        topw = ", ".join(f"{w}({n})" for w, n in s['words'].most_common(15))
        lines += [f"### {p}",
                  f"- Messages: {c} ({100*c/total:.1f}% of group)",
                  f"- Active span: {s['first'].date() if s['first'] else '?'} to {s['last'].date() if s['last'] else '?'} across {nd} active days (~{c/max(1,nd):.1f}/active day)",
                  f"- Avg message length: {avg:.0f} chars",
                  f"- Emojis used: {s['emoji']} (rate {s['emoji']/max(1,c):.2f}/msg). Top: {tope}",
                  f"- Conversation starters (after 2h+ silence): {s['inits']}",
                  f"- Questions asked: {s['questions']} | Links shared: {s['links']} | Tapback reactions given: {s['tapbacks']}",
                  f"- Top words: {topw}", ""]
    stats_txt = "\n".join(lines)
    stats_path = f"{outdir}/stats.txt"
    open(stats_path, "w").write(stats_txt)

    # ---- chunks ---- (cap count by growing chunk size)
    n = len(msgs)
    # ~2500 messages per chunk: big enough to give each sweep agent real conversational
    # context, small enough that a chunk plus the agent's reasoning fits one model window.
    n_chunks = min(args.max_chunks, max(1, (n + 2499) // 2500))
    per = (n + n_chunks - 1) // n_chunks
    chunk_paths = []
    for i in range(n_chunks):
        seg = msgs[i*per:(i+1)*per]
        if not seg:
            continue
        path = f"{chunkdir}/chunk_{i:02d}.txt"
        with open(path, "w", encoding="utf-8") as f:
            for dt, who, body in seg:
                ts = dt.strftime('%Y-%m-%d %H:%M') if dt else '????'
                f.write(f"[{ts}] {who}: {body}\n")
        chunk_paths.append(path)

    span = (f"{stats[active_people[0]]['first'].strftime('%b %Y')} to "
            f"{max(stats[p]['last'] for p in active_people if stats[p]['last']).strftime('%b %Y')}"
            if active_people else "unknown")

    # Recency boundary: chunks at/after recent_from are the most recent ~20% of the timeline.
    # Scores use the full corpus; the writeup + quotes favor this recent window.
    recent_from = int(len(chunk_paths) * 0.8)
    bi = recent_from * per
    recent_start = msgs[bi][0] if bi < len(msgs) and msgs[bi][0] else (msgs[-1][0] if msgs else None)
    recent_end = msgs[-1][0] if msgs else None
    recent_span = (f"{recent_start.strftime('%b %Y')} to {recent_end.strftime('%b %Y')}"
                   if recent_start and recent_end else span)

    manifest = {"title": title, "slug": slug, "people": active_people, "chunks": chunk_paths,
                "stats_path": stats_path, "outdir": outdir, "n_messages": n, "span": span,
                "recent_from_index": recent_from, "recent_span": recent_span}
    open(f"{outdir}/manifest.json", "w").write(json.dumps(manifest, indent=2))

    # ---- generate the workflow script ----
    wf_path = f"{outdir}/profiles_workflow.js"
    open(wf_path, "w").write(gen_workflow(manifest))

    print(json.dumps({**manifest, "n_chunks": len(chunk_paths)}, indent=2))
    print(f"\nStats:\n{stats_txt}")


def gen_workflow(m):
    tpl = open(os.path.join(os.path.dirname(__file__), "workflow_template.js")).read()
    return (tpl
            .replace("__PEOPLE_JSON__", json.dumps(m["people"]))
            .replace("__CHUNKS_JSON__", json.dumps(m["chunks"]))
            .replace("__STATS_PATH__", m["stats_path"])
            .replace("__OUTDIR__", m["outdir"])
            .replace("__RECENT_FROM__", str(m["recent_from_index"]))
            .replace("__RECENT_SPAN__", m["recent_span"])
            .replace("__TITLE__", m["title"].replace("\\", "").replace('"', "'")))


if __name__ == "__main__":
    main()
