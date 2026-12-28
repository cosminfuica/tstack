// Import from the OmO JS kernel. Only the explicit conversation reader returns text.
import { Database } from "bun:sqlite"
import { homedir } from "node:os"
import { join } from "node:path"

const tables = "orchestration_v2_projection_"
const query = sql => sql.replaceAll("audit_", tables)

const selection = query(`
  SELECT t.thread_id id, t.project_id project, t.created_at started,
         t.provider_instance_id provider
  FROM audit_threads t
  WHERE t.deleted_at IS NULL AND t.thread_id <> ?1
    AND json_extract(t.payload_json, '$.createdBy') = 'user'
    AND json_extract(t.payload_json, '$.lineage.parentThreadId') IS NULL
    AND json_extract(t.payload_json, '$.forkedFrom') IS NULL
    AND (?2 IS NULL OR t.project_id = ?2)
    AND EXISTS (
      SELECT 1 FROM audit_messages m LEFT JOIN audit_runs r ON r.run_id = m.run_id
      WHERE m.thread_id = t.thread_id AND m.role = 'user'
        AND json_extract(m.payload_json, '$.createdBy') = 'user'
        AND json_extract(m.payload_json, '$.creationSource') IN ('web', 'mobile')
        AND coalesce(r.status, '') NOT IN ('cancelled', 'rolled_back')
    )
  ORDER BY t.created_at DESC, t.thread_id
  LIMIT ?3`)

const messages = query(`
  WITH visible AS (
    SELECT m.created_at at_time, m.role,
      (m.role = 'user' AND json_extract(m.payload_json, '$.createdBy') = 'user'
       AND json_extract(m.payload_json,'$.creationSource') IN ('web','mobile')) human,
      (m.role = 'assistant' AND trim(coalesce(json_extract(m.payload_json,'$.text'),''))
       NOT IN ('', '(empty)', '[]')) reply
    FROM audit_messages m LEFT JOIN audit_runs r ON m.run_id = r.run_id
    WHERE m.thread_id = ? AND coalesce(r.status,'') NOT IN ('cancelled','rolled_back')
  )
  SELECT sum(human) humanEntries, sum(reply) assistantTexts,
    min(at_time) FILTER (WHERE human) opened,
    min(at_time) FILTER (WHERE reply AND at_time >=
      (SELECT min(at_time) FROM visible WHERE human)) firstText
  FROM visible`)

const activity = query(`
  SELECT count(*) FILTER (WHERE i.type='user_input_request') forms,
    count(*) FILTER (WHERE i.type='user_input_request' AND i.status='cancelled') cancelledForms,
    count(*) FILTER (WHERE i.type='file_change') fileEvents,
    count(*) FILTER (WHERE i.type IN ('dynamic_tool','command_execution')) tools,
    count(*) FILTER (WHERE i.type IN ('dynamic_tool','command_execution')
      AND i.status='failed') failedTools,
    count(*) FILTER (WHERE i.type='compaction') compactions
  FROM audit_turn_items i LEFT JOIN audit_runs r ON r.run_id=i.run_id
  WHERE i.thread_id=? AND coalesce(r.status,'') NOT IN ('cancelled','rolled_back')`)

const runs = query(`
  SELECT (SELECT status FROM audit_runs WHERE thread_id=?1 AND status <> 'rolled_back'
          ORDER BY ordinal DESC LIMIT 1) lastRun,
    count(*) FILTER (WHERE status='failed') failedRuns,
    count(*) FILTER (WHERE status='interrupted') interruptedRuns
  FROM audit_runs WHERE thread_id=?1`)

function summarize(rows) {
  const latency = rows.flatMap(row => {
    if (!row.opened || !row.firstText) return []
    const ms = Date.parse(row.firstText) - Date.parse(row.opened)
    return Number.isFinite(ms) && ms >= 0 ? [ms] : []
  }).sort((a,b) => a - b)
  const count = key => rows.reduce((total,row) => total + row[key], 0)
  const sessions = key => rows.filter(row => row[key] > 0).length
  const quantile = p => latency[Math.ceil(p * latency.length) - 1] ?? null
  const mid = Math.floor(latency.length / 2)
  const median = latency.length % 2 ? latency[mid] :
    latency.length ? (latency[mid - 1] + latency[mid]) / 2 : null
  return {
    rows,
    totals: {
      sessions: rows.length, projects: new Set(rows.map(r => r.project)).size,
      earliestStart: rows.at(-1)?.started ?? null, latestStart: rows[0]?.started ?? null,
      latencySamples: latency.length, medianFirstTextMs: median, p90FirstTextMs: quantile(.9),
      humanEntries: count("humanEntries"), sessionsWithFollowups: rows.filter(r => r.humanEntries > 1).length,
      forms: count("forms"), cancelledForms: count("cancelledForms"), sessionsWithForms: sessions("forms"),
      tools: count("tools"), failedTools: count("failedTools"), sessionsWithToolFailures: sessions("failedTools"),
      sessionsWithFileEvents: sessions("fileEvents"), compactions: count("compactions"),
      failedRuns: count("failedRuns"), interruptedRuns: count("interruptedRuns"),
    }
  }
}

export function sample({exclude, count = 50, compare = false, projectId = null,
  file = join(process.env.T3CODE_HOME || join(homedir(), ".t3"), "userdata/statev2.sqlite")}) {
  if (!Number.isSafeInteger(count) || count < 1 || count > 500) throw new RangeError("Count must be 1–500")
  if (!exclude || typeof exclude !== "string") throw new TypeError("Current T3 thread ID required")
  using db = new Database(file, { readonly: true, strict: true })
  db.run("PRAGMA query_only=ON")
  return db.transaction(() => {
    if (!db.query(query("SELECT 1 FROM audit_threads WHERE thread_id=?")).get(exclude)) {
      throw new RangeError("Current thread not in this store; use the T3 tools instead")
    }
    const parts = [messages, activity, runs].map(sql => db.query(sql))
    const selected = db.query(selection).all(exclude, projectId, compare ? count * 2 : count)
    const rows = selected.map(row => Object.assign(row, ...parts.map(part => part.get(row.id))))
    return { current: summarize(rows.slice(0, count)), ...(compare ? {previous: summarize(rows.slice(count))} : {}) }
  })()
}

export async function conversation(read, threadId) {
  let link
  const fetchPage = async options => {
    const page = await read("thread_read", {threadId, view:"messages", runLimit:1, maxCharsPerItem:20000, ...options})
    // T3 returns the complete thread header only on the initial page.
    if (page.thread?.threadId !== threadId ||
        ((options.afterPosition === -1 || page.thread.createdBy != null) && page.thread.createdBy !== "user") ||
        page.thread.parentThreadId || !Array.isArray(page.items)) {
      throw new Error("Missing or non-root conversation; check the selected history")
    }
    if (options.afterPosition === -1) link = page.thread.link
    return page
  }
  let cursor = -1
  const unique = new Map()
  for (;;) {
    const page = await fetchPage({afterPosition:cursor, limit:100})
    for (const item of page.items) {
      if (!["user_message","assistant_message"].includes(item.type) ||
          (item.type === "user_message" && item.createdBy !== "user")) continue
      if (!item.itemId || typeof item.text !== "string") throw new Error("Unreadable message")
      if (unique.has(item.itemId)) continue
      let text = item.text
      let part = item
      let offset = 0
      while (part.textTruncated) {
        const next = part.nextTextOffset
        if (!Number.isSafeInteger(next) || next <= offset) throw new Error("Message offset stalled")
        offset = next
        part = (await fetchPage({itemId:item.itemId, textOffset:offset})).items[0]
        if (part?.itemId !== item.itemId || typeof part.text !== "string") throw new Error("Missing continuation")
        text += part.text
      }
      unique.set(item.itemId, {at:item.updatedAt, role:item.createdBy, run:item.runId, position:item.position, text})
    }
    if (!page.hasMore) {
      const items = [...unique.values()].sort((a,b) => a.at.localeCompare(b.at) || a.position - b.position)
      return {link, items}
    }
    if (!Number.isSafeInteger(page.nextPosition) || page.nextPosition <= cursor) throw new Error("History cursor stalled")
    cursor = page.nextPosition
  }
}
