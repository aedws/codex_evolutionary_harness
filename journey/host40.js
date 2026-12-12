// Codex functions.exec adapter. Supply a trusted ephemeral transcript from the host,
// never from the target repository. No consent storage or product execution.
async function beforeQuestion(tools, request, history, dedicated) {
  const bytes = Array.from(unescape(encodeURIComponent(JSON.stringify({request,history,trusted:true}))), c=>c.charCodeAt(0));
  const cmd = "$env:PYTHONUTF8='1'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; py -B -c \"import subprocess,sys;sys.exit(subprocess.run([sys.executable,'-B','ops/context.py','--dispatch'],input=bytes(["+bytes.join(",")+"])).returncode)\"";
  const out = await tools.exec_command({cmd});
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
