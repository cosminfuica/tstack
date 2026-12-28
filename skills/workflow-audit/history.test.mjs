import { expect, test } from "bun:test"
import { Database } from "bun:sqlite"
import { mkdtempSync, rmSync } from "node:fs"
import { join } from "node:path"
import { tmpdir } from "node:os"
import { conversation, sample } from "./history.mjs"

test("page two drops the owner field; retain human follow-ups, long answers and the original link", async () => {
  const first = {threadId:"first", createdBy:"user", link:"thread-link"}
  const more = {threadId:"first"}
  const message = {itemId:"A",type:"assistant_message",createdBy:"agent",updatedAt:"2026-01-03",text:"first"}
  const reply = {itemId:"B",type:"user_message",createdBy:"user",updatedAt:"2026-01-04",text:"continue"}
  const read = async (_, args) => {
    if (args.afterPosition === -1) return {
      thread:first, items:[{...message,textTruncated:true,nextTextOffset:5}],hasMore:true,nextPosition:7,
    }
    if (args.itemId === "A" && args.textOffset === 5) return {thread:more,items:[{...message,text:" page"}]}
    if (args.afterPosition === 7) return {
      thread:more,items:[message,{...reply,itemId:"C",createdBy:"agent"},reply],hasMore:false,
    }
    throw Error("Unexpected read")
  }
  const result = await conversation(read, first.threadId)
  expect(result.link).toBe("thread-link")
  expect(result.items.map(x=>x.text)).toEqual(["first page","continue"])
})

test("reject child or mismatched conversations and non-advancing cursors", async () => {
  for (const thread of [{threadId:"id",createdBy:"agent"},{threadId:"else",createdBy:"user"},
    {threadId:"id",createdBy:"user",parentThreadId:"parent"}]) {
    await expect(conversation(async()=>({thread,items:[]}),"id")).rejects.toThrow()
  }
  await expect(conversation(async()=>({
    thread:{threadId:"id",createdBy:"user"},items:[],hasMore:true,nextPosition:-1,
  }),"id")).rejects.toThrow("cursor")
})

test("sample excludes automation, inherited history, canceled turns and self; separates the preceding window", () => {
  const dir = mkdtempSync(join(tmpdir(),"workflow-sample-"))
  try {
    const file = join(dir,"history.db")
    using db = new Database(file)
    const table = "orchestration_v2_projection_"
    db.exec(`
      CREATE TABLE ${table}threads(thread_id,project_id,created_at,provider_instance_id,deleted_at,payload_json);
      CREATE TABLE ${table}messages(thread_id,run_id,created_at,role,payload_json);
      CREATE TABLE ${table}runs(thread_id,run_id,ordinal,status);
      CREATE TABLE ${table}turn_items(thread_id,run_id,type,status);
    `)
    const thread = db.query(`INSERT INTO ${table}threads VALUES(?,?,?,'omo',?,?)`)
    const msg = db.query(`INSERT INTO ${table}messages VALUES(?,?,?,?,?)`)
    const human = JSON.stringify({createdBy:"user",creationSource:"web",text:"private example"})
    const bot = JSON.stringify({createdBy:"agent",creationSource:"server",text:"background notice"})
    const names = ["old","other","latest","deleted","fork","child","empty","current"]
    for (const [index,id] of names.entries()) {
      thread.run(id,id==="other"?"b":"a",`2026-01-0${index+1}`,id==="deleted"?"gone":null,JSON.stringify({
        createdBy:id==="child"?"agent":"user", lineage:{parentThreadId:id==="fork"?"old":null},
      }))
      msg.run(id,null,"2026-01-01T10:00:00Z","user",id==="empty"?bot:human)
    }
    db.exec(`
      INSERT INTO ${table}runs VALUES ('latest','bad',1,'rolled_back'),('latest','good',2,'completed');
      INSERT INTO ${table}turn_items VALUES ('latest','bad','dynamic_tool','failed'),
        ('latest','good','dynamic_tool','failed'),('latest','good','user_input_request','cancelled');
    `)
    msg.run("latest","good","2026-01-01T10:00:02Z","user",bot)
    msg.run("latest","bad","2026-01-01T10:00:03Z","user",human)
    msg.run("latest","good","2026-01-01T10:00:04Z","assistant",bot)
    const {current,previous}=sample({file,exclude:"current",count:2,compare:true})
    expect(current.rows.map(r=>r.id)).toEqual(["latest","other"])
    expect(previous.rows.map(r=>r.id)).toEqual(["old"])
    expect(current.totals).toMatchObject({latencySamples:1,medianFirstTextMs:4000,humanEntries:2,
      failedTools:1,sessionsWithFollowups:0,cancelledForms:1})
    expect(previous.totals.medianFirstTextMs).toBeNull()
    expect(JSON.stringify(current)).not.toContain("private example")
    expect(sample({file,exclude:"current",projectId:"b"}).current.rows.map(r=>r.id)).toEqual(["other"])
    expect(()=>sample({file,exclude:"missing"})).toThrow()
  } finally {
    rmSync(dir,{recursive:true})
  }
})
