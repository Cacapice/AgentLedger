#!/usr/bin/env node
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import { executeSecureGateway, AuditClient, DurableRunStore, EffectLedger, buildRunManifest, compareReplay } from "@agent-ledger/sdk";

const baseUrl = process.env.AGENT_LEDGER_URL;
const apiKey = process.env.AGENT_LEDGER_API_KEY;
const client = baseUrl && apiKey ? new AuditClient({baseUrl, apiKey}) : null;
const runs = new DurableRunStore();
const effects = new EffectLedger();

function stable(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value && typeof value === "object") return `{${Object.keys(value as object).sort().map(k => `${JSON.stringify(k)}:${stable((value as Record<string,unknown>)[k])}`).join(",")}}`;
  return JSON.stringify(value);
}
function digest(value: unknown): string { return createHash("sha256").update(stable(value)).digest("hex"); }

async function verifyFile(path: string) {
  const text = await readFile(path, "utf8");
  let previous: string | null = null;
  let chainId: string | null = null;
  let count = 0;
  for (const [index,line] of text.split(/\r?\n/).entries()) {
    if (!line.trim()) continue;
    count++;
    const event = JSON.parse(line);
    chainId ??= event.chain_id;
    if (event.chain_id !== chainId) return {valid:false,line:index+1,reason:"chain_id changed",events:count};
    if (event.sequence_number !== count) return {valid:false,line:index+1,reason:"sequence_number mismatch",events:count};
    if ((event.prev_event_hash ?? null) !== previous) return {valid:false,line:index+1,reason:"prev_event_hash mismatch",events:count};
    const {event_hash,...rest}=event;
    const expected=digest(rest);
    if (event_hash !== expected) return {valid:false,line:index+1,reason:"event_hash mismatch",events:count};
    previous=event_hash;
  }
  return {valid:true,events:count,chain_id:chainId,head_hash:previous};
}

const server = new McpServer({name:"agent-ledger",version:"0.3.0"});
server.tool("secure_execute", "Forward a signed execution envelope to the trusted gateway", {envelope:z.unknown(), approval:z.unknown().optional(), delegation:z.unknown().optional()}, async args=>{
  const url=process.env.AGENT_LEDGER_SECURE_GATEWAY_URL;
  if (!url) return {content:[{type:"text",text:"Secure gateway not configured"}],isError:true};
  try { const result=await executeSecureGateway(url,args.envelope,args.approval,args.delegation); return {content:[{type:"text",text:JSON.stringify(result)}]}; }
  catch { return {content:[{type:"text",text:"Denied or outcome unknown; reconcile before retry"}],isError:true}; }
});
server.tool("audit_record","Record a consequential agent action in the hosted Agent Ledger",{
  agent_id:z.string(),action_type:z.string(),tool_name:z.string(),execution_status:z.enum(["SUCCESS","FAILED","BLOCKED_BY_POLICY","CANCELLED"]),input_parameters:z.record(z.unknown()).optional(),output_summary:z.record(z.unknown()).optional(),trace_id:z.string().optional(),session_id:z.string().optional()
},async args=>{
  if(!client) return {content:[{type:"text",text:"AGENT_LEDGER_URL and AGENT_LEDGER_API_KEY are required"}],isError:true};
  const result=await client.record(args);
  return {content:[{type:"text",text:JSON.stringify(result,null,2)}]};
});
server.tool("audit_get_receipt","Retrieve and verify a hosted Agent Ledger action receipt",{receipt_id:z.string()},async({receipt_id})=>{
  if(!client) return {content:[{type:"text",text:"AGENT_LEDGER_URL and AGENT_LEDGER_API_KEY are required"}],isError:true};
  return {content:[{type:"text",text:JSON.stringify(await client.receipt(receipt_id),null,2)}]};
});
server.tool("audit_check_policy","Evaluate a simple amount threshold before a consequential action",{amount:z.number(),approval_over:z.number().optional(),deny_over:z.number().optional()},async({amount,approval_over,deny_over})=>{
  const decision=deny_over!==undefined&&amount>deny_over?"DENY":approval_over!==undefined&&amount>approval_over?"REQUIRE_APPROVAL":"ALLOW";
  return {content:[{type:"text",text:JSON.stringify({decision,amount,approval_over,deny_over})}]};
});
server.tool("audit_usage","Read current tenant usage from Agent Ledger",{},async()=>{
  if(!client) return {content:[{type:"text",text:"AGENT_LEDGER_URL and AGENT_LEDGER_API_KEY are required"}],isError:true};
  return {content:[{type:"text",text:JSON.stringify(await client.usage(),null,2)}]};
});
server.tool("audit_verify_file","Verify a local Agent Ledger JSONL hash chain",{path:z.string()},async({path})=>({content:[{type:"text",text:JSON.stringify(await verifyFile(path),null,2)}]}));


server.tool("run_create","Create an explicitly identified agent run",{run_id:z.string().uuid().optional()},async({run_id})=>({content:[{type:"text",text:JSON.stringify(runs.create(run_id as Parameters<typeof runs.create>[0]),null,2)}]}));
server.tool("run_acquire","Acquire a run and receive a fencing token",{run_id:z.string(),owner:z.string()},async({run_id,owner})=>({content:[{type:"text",text:JSON.stringify(runs.acquire(run_id,owner),null,2)}]}));
server.tool("run_checkpoint","Checkpoint a run; stale fencing tokens are rejected",{run_id:z.string(),lease_token:z.string(),step:z.string(),checkpoint:z.unknown(),status:z.enum(["RUNNING","WAITING"]).optional()},async a=>({content:[{type:"text",text:JSON.stringify(runs.checkpoint(a.run_id,a.lease_token,a.step,a.checkpoint,a.status??"RUNNING"),null,2)}]}));
server.tool("effect_propose","Register an external effect without executing it",{run_id:z.string(),tool_name:z.string(),idempotency_key:z.string(),request:z.unknown(),metadata:z.record(z.unknown()).optional()},async a=>({content:[{type:"text",text:JSON.stringify(await effects.propose(a),null,2)}]}));
server.tool("effect_transition","Advance an effect lifecycle. COMMITTED/FAILED after UNKNOWN is reconciliation, not re-execution.",{effect_id:z.string(),status:z.enum(["AUTHORIZED","ATTEMPTED","COMMITTED","FAILED","UNKNOWN","CANCELLED"]),response:z.unknown().optional(),metadata:z.record(z.unknown()).optional()},async a=>({content:[{type:"text",text:JSON.stringify(await effects.transition(a.effect_id,a.status,a.response,a.metadata),null,2)}]}));
server.tool("run_manifest","Build RFC 8785/SHA-256 Merkle commitments for supplied run evidence",{run_id:z.string(),events:z.array(z.unknown()),effects:z.array(z.unknown()),metadata:z.record(z.unknown()).optional()},async a=>({content:[{type:"text",text:JSON.stringify(await buildRunManifest(a.run_id,a.events,a.effects,a.metadata??{}),null,2)}]}));
server.tool("replay_compare","Compare recorded and replayed evidence without executing external effects",{expected:z.array(z.unknown()),actual:z.array(z.unknown())},async a=>({content:[{type:"text",text:JSON.stringify(await compareReplay(a.expected,a.actual),null,2)}]}));

await server.connect(new StdioServerTransport());
