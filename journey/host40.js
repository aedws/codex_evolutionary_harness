// Codex functions.exec adapter. Supply a trusted ephemeral transcript from the host,
// never from the target repository. No consent storage or product execution.
async function beforeQuestion(tools, request, history, dedicated, workdir) {
  const bytes = Array.from(unescape(encodeURIComponent(JSON.stringify({request,history,trusted:true}))), c=>c.charCodeAt(0));
  const cmd = "$env:PYTHONUTF8='1'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; py -B -c \"import subprocess,sys;sys.exit(subprocess.run([sys.executable,'-B','ops/context.py','--dispatch'],input=bytes(["+bytes.join(",")+"])).returncode)\"";
  const out = await tools.exec_command(workdir ? {cmd,workdir} : {cmd});
  if (out.exit_code !== 0) throw Error("질문 범위를 다시 확인하세요.");
  const result = JSON.parse(out.output);
  if (result.gate) return dedicated(result.gate);
  if (!result.ask) return result;
  if (!tools.message_user__request_user_input || !result.prompt) throw Error("직접 질문 도구가 필요합니다.");
  return tools.message_user__request_user_input({questions:[{
    id:"scope",header:"범위 확인",question:result.prompt.question,
    options:[{label:"보류",description:"이 작업을 진행하지 않습니다."},
             {label:"허용",description:"이번에 명시한 범위만 허용합니다."}]
  }]});
}

// Expose only this surface to the harness workflow. The raw Codex tools remain
// owned by the enclosing application and are never installed or patched globally.
function questionHost(tools, host) {
  const {subject,project,revision,workdir}=host;
  if (!workdir || ![subject,project,revision].every(x=>typeof x==="string" && x.trim()))
    throw Error("호스트와 프로젝트 범위가 필요합니다.");
  const route=async (kind, item)=>{
    const {target,scope,action,question}=item;
    const occasion=kind==="external" ? await host.newOperation() : "session";
    const request={subject,project,revision,target,scope,action,question,kind,occasion};
    // Fetch each time. The host, not a project document, owns the active transcript.
    const history=kind==="external" ? [] : await host.current(Object.freeze({...request}));
    if (!Array.isArray(history)) throw Error("대화 기록을 확인할 수 없습니다.");
    return beforeQuestion(tools,request,history,r=>host.dedicated(r),workdir);
  };
  return Object.freeze(Object.fromEntries(
    ["answer","permission","external","understanding","acceptance"].map(kind=>[kind,item=>route(kind,item)])));
}
if (typeof module!=="undefined") module.exports={questionHost,beforeQuestion};
