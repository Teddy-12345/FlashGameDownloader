// Tauri 2 壳：仅通过固定 JSON 协议调度本地 Python 内核，不开放 shell。
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
mod contracts;
use contracts::{Operation, ToolError};
use serde_json::Value;
use std::{io::Write, path::PathBuf, process::{Command, Stdio}, sync::Mutex};

fn error(message: impl ToString) -> ToolError { ToolError { code: "TOOL_ERROR", message: message.to_string() } }

#[tauri::command]
async fn tool_request(operation: Operation, payload: Value) -> Result<Value, ToolError> {
    // 序列化变更；避免同时打开多个系统选择器或覆盖资料。
    tauri::async_runtime::spawn_blocking(move || {
        static LOCK: Mutex<()> = Mutex::new(());
        let _guard = LOCK.lock().map_err(error)?;
        #[cfg(debug_assertions)]
        let (root, interpreter) = (
            PathBuf::from(env!("CARGO_MANIFEST_DIR")).join(".."),
            ".venv/Scripts/python.exe",
        );
        #[cfg(not(debug_assertions))]
        let (root, interpreter) = (
            std::env::current_exe().map_err(error)?.parent()
                .ok_or_else(|| error("无法定位程序目录"))?.to_owned(),
            "runtime/python.exe",
        );
        let python = root.join(interpreter);
        if !python.is_file() { return Err(error("Python 运行时缺失，请检查程序目录是否完整")); }
        let mut command = Command::new(python);
        command.arg("-X").arg("utf8").arg(root.join("core/worker.py")).current_dir(&root)
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
        #[cfg(windows)] {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x08000000);
        }
        let mut child = command.spawn().map_err(error)?;
        let input = serde_json::to_vec(&serde_json::json!({"operation":operation.as_str(),"payload":payload})).map_err(error)?;
        child.stdin.take().ok_or_else(||error("内核输入不可用"))?.write_all(&input).map_err(error)?;
        let output = child.wait_with_output().map_err(error)?;
        let reply: Value = serde_json::from_slice(&output.stdout).map_err(|_|error(String::from_utf8_lossy(&output.stderr)))?;
        if reply["ok"] == true { Ok(reply["data"].clone()) } else { Err(error(reply["error"].as_str().unwrap_or("内核执行失败"))) }
    }).await.map_err(error)?
}
fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![tool_request])
        .run(tauri::generate_context!()).expect("工具启动失败");
}
