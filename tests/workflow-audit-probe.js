// Explicit RPC test extension, never auto-loaded. No model connection or audit.
export default function probe(pi) {
  pi.registerProvider("local-audit-probe", {
    baseUrl:"http://127.0.0.1:1/v1", apiKey:"unused", api:"openai-completions",
    models:[{id:"offline",name:"Offline",input:["text"],reasoning:false,
      cost:{input:0,output:0,cacheRead:0,cacheWrite:0},contextWindow:128000,maxTokens:16}],
  })
  pi.on("before_agent_start", (event,ctx) => {
    if (event.preview) return
    const text=event.prompt
    ctx.ui.notify(JSON.stringify({
      offline:ctx.model?.provider==="local-audit-probe",
      slash:text.includes("~/.omo/agent/skills/workflow-audit/SKILL.md"),
      defaultScope:text.includes("Audit scope or focus: default"),
      explicitScope:text.includes("25 compare verification"),
      skill:text.includes("## Collect real conversations") && text.includes("## Measure and diagnose"),
    }),"info")
  })
  pi.on("agent_start", (_,ctx) => ctx.abort())
}
