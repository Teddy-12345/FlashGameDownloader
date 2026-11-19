// 为独立工具生成命令权限。
fn main() {
    tauri_build::try_build(tauri_build::Attributes::new().app_manifest(
        tauri_build::AppManifest::new().commands(&["tool_request"]),
    )).expect("权限生成失败");
}
